"""Private upload storage tied to the business SQLite database."""
from .config import ConfigError


_TABLES = {
    "starter_uploads": """CREATE TABLE starter_uploads (
        id TEXT PRIMARY KEY NOT NULL, path TEXT NOT NULL UNIQUE CHECK(path=id),
        name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL,
        sha256 TEXT NOT NULL, created_at INTEGER NOT NULL, uploader TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('staging','pending','committed')),
        binding TEXT, entity_type TEXT, entity_id TEXT,
        CHECK((entity_type IS NULL) = (entity_id IS NULL))
    )""",
    "starter_upload_deletions": """CREATE TABLE starter_upload_deletions (
        id TEXT PRIMARY KEY NOT NULL, attempted_at INTEGER NOT NULL DEFAULT 0
    )""",
}


def has_upload_store(conn):
    """Refuse partial or unrelated tables before reading or writing reserved metadata."""
    rows = conn.execute("SELECT lower(name), sql FROM sqlite_schema WHERE lower(name) IN (?, ?)",
                        tuple(_TABLES))
    found = dict(rows)
    if found and found != _TABLES:
        raise ConfigError("Incompatible starter_uploads or starter_upload_deletions table")
    return bool(found)


def prepare_upload_store(conn, data_dir):
    """Install both tables within the caller's migration transaction."""
    root = data_dir / "uploads"
    if root.is_symlink() or root.is_junction():
        raise ConfigError("The uploads directory must not be a link")
    root.mkdir(mode=0o700, exist_ok=True)
    if not has_upload_store(conn):
        for statement in _TABLES.values():
            conn.execute(statement)
        conn.execute("CREATE INDEX starter_upload_owner ON starter_uploads(entity_type, entity_id, created_at)")
        conn.execute("CREATE INDEX starter_upload_age ON starter_uploads(state, created_at)")


def snapshot_uploads(conn, data_dir, target):
    """Copy only files committed in this private SQLite snapshot, even after opt-out."""
    import hashlib
    import shutil

    from .upload_files import UploadError, upload_path

    if not has_upload_store(conn):
        return None

    # A restore starts with no usable drafts and no work from the live deletion queue.
    conn.execute("PRAGMA foreign_keys=ON")
    with conn:
        conn.execute("DELETE FROM starter_uploads WHERE state != 'committed'")
        conn.execute("DELETE FROM starter_upload_deletions")

    sidecar = target.with_suffix(".uploads")
    try:
        sidecar.mkdir(mode=0o700)
        for name, size, digest in conn.execute("SELECT path, size, sha256 FROM starter_uploads"):
            source = upload_path(data_dir, name)
            destination = sidecar / name
            if source.stat().st_size != size:
                raise ConfigError("Upload backup incomplete. Check the original file sizes.")
            shutil.copyfile(source, destination)
            for path in (source, destination):
                with path.open("rb") as stream:
                    if path.stat().st_size != size or hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                        raise ConfigError("Upload backup incomplete. File verification failed.")
    except (OSError, UploadError) as exc:
        raise ConfigError("Upload backup incomplete. Check private files and backup storage.") from exc
    return sidecar
