"""Private staging, business transactions and asynchronous expiry."""
from io import BytesIO
from threading import Event, Thread

import pytest
from flask import session
from werkzeug.datastructures import FileStorage

from core import upload_cleanup, uploads
from core.bootstrap import create_app
from core.config import load_settings
from core.database import get_database
from core.security import set_password


@pytest.fixture
def app(tmp_path):
    (tmp_path / "settings.toml").write_text("[features]\ndatabase=true\nauthentication=true\nuploads=true\n")
    settings = load_settings(data_dir=tmp_path)
    set_password(settings, "Test-only-password-123")
    app = create_app(settings)
    app.extensions["starter_database"].prepare()
    with app.test_request_context():
        session["admin"] = True
        yield app


def stage(name="invoice.csv"):
    file = FileStorage(BytesIO(b"a,b\n1,2"), filename=name)
    return uploads.save_upload(file, draft="one")


def test_bound_staging_and_atomic_attachments(app):
    db = get_database()
    a, b = stage(), stage("second.csv")
    assert uploads.get_upload(a.id, draft="other") is None
    with app.test_request_context():
        session["admin"] = True
        assert uploads.get_upload(a.id, draft="one") is None
    with pytest.raises(uploads.UploadError), db.write() as conn:
        uploads.commit_upload(conn, a.id, draft="one", entity_type="order", entity_id=8)
        uploads.commit_upload(conn, b.id, draft="other")
    assert uploads.get_upload(a.id, draft="one") == a
    with db.write() as conn:
        for item in (b, a):
            uploads.commit_upload(conn, item.id, draft="one", entity_type="order", entity_id=8)
    assert uploads.get_attachments("order", 9) == []
    assert [r.id for r in uploads.get_attachments("order", "8")] == [a.id, b.id]
    with pytest.raises(uploads.UploadError), db.write() as conn:
        uploads.commit_upload(conn, a.id, draft="one")
    assert uploads.download_upload(a.id).headers["Content-Disposition"].startswith("attachment")
    with pytest.raises(uploads.UploadError):
        uploads.download_upload(a.id, inline=True)


def test_shared_file_deletion_requires_last_link_and_commit(app, tmp_path):
    item = stage()
    db = get_database()
    with db.write() as conn:
        conn.execute("CREATE TABLE links(record INTEGER, file TEXT REFERENCES starter_uploads(id))")
        uploads.commit_upload(conn, item.id, draft="one")
        conn.executemany("INSERT INTO links VALUES (?, ?)", [(1, item.id), (2, item.id)])
    with pytest.raises(uploads.UploadError), db.write() as conn:
        conn.execute("DELETE FROM links WHERE record=1")
        uploads.delete_upload(conn, item.id)
    with pytest.raises(RuntimeError), db.write() as conn:
        conn.execute("DELETE FROM links")
        uploads.delete_upload(conn, item.id)
        raise RuntimeError("stale edit")
    upload_cleanup.cleanup(db)
    path = tmp_path / "uploads" / item.id
    assert path.is_file() and uploads.get_upload(item.id)
    with db.write() as conn:
        conn.execute("DELETE FROM links")
        uploads.delete_upload(conn, item.id)
    assert uploads.get_upload(item.id) is None
    upload_cleanup.cleanup(db)
    assert not path.exists()
