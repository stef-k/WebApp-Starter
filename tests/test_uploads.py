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


def stage(name="invoice.csv", data=b"a,b\n1,2"):
    file = FileStorage(BytesIO(data), filename=name, content_length=1)
    return uploads.save_upload(file, draft="one")


def test_lower_limit_only_applies_to_new_uploads(app, tmp_path):
    assert app.config["STARTER_SETTINGS"]["uploads"]["max_file_size_mb"] == 25
    data = b"x" * (1024 * 1024 + 1)
    item = stage(data=data)
    with get_database().write() as conn:
        uploads.commit_upload(conn, item.id, draft="one", entity_type="order", entity_id=8)

    with (tmp_path / "settings.toml").open("a") as settings:
        settings.write("[uploads]\nmax_file_size_mb=1\n")
    restarted = create_app(load_settings(data_dir=tmp_path))
    with restarted.test_request_context():
        session["admin"] = True
        assert stage(data=data[:-1]).size == len(data) - 1
        with pytest.raises(uploads.UploadError, match="1 MiB") as error:
            stage(data=data)
        assert error.value.status == 413
        assert b"".join(uploads.download_upload(item.id).response) == data
        backup = get_database().backup()
        assert (backup.with_suffix(".uploads") / item.id).read_bytes() == data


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


def test_expiry_serializes_against_claim_and_retries_failed_removals(app, tmp_path, monkeypatch):
    db = get_database()
    committed, abandoned, expired = stage(), stage(), stage()
    with db.write() as conn:
        conn.execute("UPDATE starter_uploads SET created_at=0 WHERE id!=?", (committed.id,))
    with pytest.raises(uploads.UploadError) as error, db.write() as conn:
        uploads.commit_upload(conn, expired.id, draft="one")
    assert error.value.status == 409
    # A worker arriving during a successful claim must skip the newly committed row,
    # even if it is now past its 24-hour deadline. This also covers a failed unlink.
    started = Event()
    def worker():
        started.set()
        upload_cleanup.cleanup(db)

    blocked = tmp_path / "uploads" / abandoned.id
    original = type(blocked).unlink

    def refuse(path, **kwargs):
        if path == blocked:
            raise OSError("Busy")
        original(path, **kwargs)

    monkeypatch.setattr(type(blocked), "unlink", refuse)
    monkeypatch.setattr(upload_cleanup, "time", lambda: committed.created_at + upload_cleanup.LIFETIME)
    with db.write() as conn:
        thread = Thread(target=worker)
        thread.start()
        assert started.wait(2)
        uploads.commit_upload(conn, committed.id, draft="one")
    thread.join(10)
    assert not thread.is_alive()
    assert blocked.is_file() and not blocked.with_name(expired.id).exists()
    monkeypatch.setattr(type(blocked), "unlink", original)
    upload_cleanup.cleanup(db)
    assert not blocked.exists() and uploads.get_upload(committed.id)


def test_failed_cleanup_does_not_change_response_or_prevent_retry(app, monkeypatch, caplog):
    # Run the worker synchronously here to control both failure modes.
    clock = 0

    def start(thread):
        if not clock:
            raise RuntimeError("launch failed")
        thread.run()

    monkeypatch.setattr(upload_cleanup, "monotonic", lambda: clock)
    monkeypatch.setattr(upload_cleanup.Thread, "start", start)
    def unavailable(db):
        raise OSError("private file name")

    monkeypatch.setattr(upload_cleanup, "cleanup", unavailable)
    client = app.test_client()
    for clock in (0, 6 * 3600):
        response = client.get("/login")
        assert response.status_code == 200 and b"Administrator login" in response.data
    assert "Could not start" in caplog.text and "cleanup failed" in caplog.text
    assert "private file name" not in caplog.text
    assert not upload_cleanup._running.locked()
