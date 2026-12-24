"""Private attachments. Applications authorize the record and issue draft tokens."""
from dataclasses import dataclass
from functools import wraps
from hashlib import sha256
from io import BytesIO
import sqlite3
from time import time
from uuid import uuid4

from flask import current_app, send_file

from .config import ConfigError
from .database import get_database
from .security import current_account, csrf_token
from .upload_cleanup import LIFETIME, init_cleanup
from .upload_files import UploadError, upload_path, validate_upload


@dataclass(frozen=True)
class Upload:
    """Public metadata, excluding storage details and pending credentials."""
    id: str
    name: str
    mime: str
    size: int
    created_at: int
    uploader: str
    state: str
    entity_type: str | None
    entity_id: str | None


def _metadata(row):
    return Upload(**{key: row[key] for key in Upload.__annotations__})


def _storage(operation):
    @wraps(operation)
    def checked(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except (OSError, sqlite3.Error, ConfigError) as exc:
            raise UploadError("Upload storage is unavailable.", 500) from exc
    return checked


def _enabled():
    return current_app.config["STARTER_SETTINGS"]["features"]["uploads"]


def _binding(draft):
    if not isinstance(draft, str) or not draft.strip() or not current_account():
        return None
    return sha256(f"{csrf_token()}:{draft}".encode()).hexdigest()


def _owner(entity_type, entity_id):
    if type(entity_id) is int:
        entity_id = str(entity_id)
    if not all(isinstance(s, str) and s.strip() for s in (entity_type, entity_id)):
        raise UploadError("Supply both the record type and ID.")
    return entity_type, entity_id


def _write(conn):
    if not _enabled():
        raise UploadError("Uploads are disabled.", 404)
    if not conn.in_transaction:
        raise UploadError("Use the record's write transaction.")


def _path(row):
    if row["path"] != row["id"]:
        raise UploadError("Invalid upload storage.", 500)
    return upload_path(current_app.config["STARTER_DATA_DIR"], row["id"])


@_storage
def save_upload(file, *, draft) -> Upload:
    """Validate and stage a single file for this authenticated session and draft."""
    if not _enabled():
        raise UploadError("Uploads are disabled.", 404)
    binding = _binding(draft)
    if not binding:
        raise UploadError("Sign in and start a new draft.", 409)
    limit = current_app.config["STARTER_SETTINGS"]["uploads"]["max_file_size_mb"]
    name, mime, content = validate_upload(file, max_file_size_mb=limit)
    db = get_database()
    uid = uuid4().hex
    path = upload_path(db.settings.data_dir, uid)
    if path.exists():
        raise UploadError("Cannot create upload.", 500)
    # Reserve the ID before writing, so even interrupted writes can be reclaimed.
    with db.write() as conn:
        conn.execute("""INSERT INTO starter_uploads
            (id,path,name,mime,size,sha256,created_at,uploader,state,binding)
            VALUES (?,?,?,?,?,?,?,?,'staging',?)""",
            (uid, uid, name, mime, len(content), sha256(content).hexdigest(),
             int(time()), current_account()["username"], binding))
    with path.open("xb") as target:
        target.write(content)
    with db.write() as conn:
        row = conn.execute("""UPDATE starter_uploads SET state='pending'
            WHERE id=? AND state='staging' RETURNING *""", (uid,)).fetchone()
        if not row:
            raise UploadError("Draft expired. Upload the file again.", 409)
        return _metadata(row)


@_storage
def commit_upload(conn, upload_id, *, draft, entity_type=None, entity_id=None) -> Upload:
    """Claim a pending file in the record write. Omit both owner fields for app links."""
    _write(conn)
    if entity_type is not None or entity_id is not None:
        entity_type, entity_id = _owner(entity_type, entity_id)
    row = conn.execute("""SELECT * FROM starter_uploads WHERE id=? AND state='pending'
        AND binding=? AND created_at>?""", (upload_id, _binding(draft), int(time()) - LIFETIME)).fetchone()
    if not row or not _available(row):
        raise UploadError("Upload unavailable or draft expired. Upload the file again.", 409)
    return _metadata(conn.execute("""UPDATE starter_uploads SET state='committed',
        binding=NULL, entity_type=?, entity_id=? WHERE id=? RETURNING *""",
        (entity_type, entity_id, upload_id)).fetchone())


def _available(row):
    try:
        return _path(row).stat().st_size == row["size"]
    except FileNotFoundError:
        return False


def _lookup(uid, draft):
    if not _enabled():
        return None
    with get_database().read() as conn:
        row = conn.execute("SELECT * FROM starter_uploads WHERE id=?", (uid,)).fetchone()
    if not row:
        return None
    if row["state"] != "committed":
        if row["state"] != "pending" or row["created_at"] <= int(time()) - LIFETIME:
            return None
        if not row["binding"] or row["binding"] != _binding(draft):
            return None
    return row if _available(row) else None


@_storage
def get_upload(upload_id, *, draft=None) -> Upload | None:
    """Get metadata for a committed upload or a pending one in the current draft."""
    row = _lookup(upload_id, draft)
    return _metadata(row) if row else None


@_storage
def get_attachments(entity_type, entity_id) -> list[Upload]:
    """List a record's committed attachments in creation order."""
    if not _enabled():
        return []
    with get_database().read() as conn:
        rows = conn.execute("""SELECT * FROM starter_uploads WHERE state='committed'
            AND entity_type=? AND entity_id=? ORDER BY created_at, rowid""", _owner(entity_type, entity_id))
        return [_metadata(row) for row in rows]


def _content(row, image):
    if not row:
        raise UploadError("Upload unavailable.", 404)
    if image and row["mime"] not in {"image/png", "image/jpeg", "image/webp"}:
        raise UploadError("Choose a supported image.")
    with _path(row).open("rb") as source:
        content = source.read(row["size"] + 1)
    if sha256(content).hexdigest() != row["sha256"]:
        raise UploadError("Upload integrity check failed.", 500)
    return content


@_storage
def read_image(upload_id) -> bytes:
    """Read an authorized committed image without making an HTTP request."""
    return _content(_lookup(upload_id, None), True)


@_storage
def download_upload(upload_id, *, draft=None, inline=False):
    """Serve an app-authorized file, restricting inline content to validated images."""
    row = _lookup(upload_id, draft)
    content = _content(row, inline)
    response = send_file(BytesIO(content), mimetype=row["mime"], as_attachment=not inline, download_name=row["name"])
    response.cache_control.no_store = True
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@_storage
def delete_upload(conn, upload_id):
    """Request removal after commit. The app removes its last link first."""
    _write(conn)
    try:
        result = conn.execute("DELETE FROM starter_uploads WHERE id=? AND state='committed'", (upload_id,))
    except sqlite3.IntegrityError as exc:
        raise UploadError("Remove remaining file references first.", 409) from exc
    if not result.rowcount:
        raise UploadError("Upload unavailable.", 404)
    conn.execute("INSERT INTO starter_upload_deletions(id) VALUES (?)", (upload_id,))
