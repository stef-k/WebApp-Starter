from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest

from core.bootstrap import create_app
from core.config import ConfigError, initialize, load_settings
from core.database import Database, get_database
from core.server import run

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def project(tmp_path):
    root = tmp_path / "program"
    root.mkdir()
    for name in ("app", "core"):
        shutil.copytree(ROOT / name, root / name)
    data = tmp_path / "local data"
    data.mkdir()
    (data / "settings.toml").write_text("[features]\ndatabase=true\n", encoding="utf-8")
    return root, data

def database(project):
    root, data = project
    settings = load_settings(root=root, data_dir=data)
    return Database(settings)

def test_fresh_migration_and_transactions(project):
    db = database(project)
    assert not db.path.exists()
    db.prepare()
    assert db.marker.exists()
    with db.write() as conn:
        conn.execute("INSERT INTO items(name) VALUES (?)", ("Office chair",))
    with pytest.raises(RuntimeError):
        with db.write() as conn:
            conn.execute("INSERT INTO items(name) VALUES (?)", ("Fail",))
            raise RuntimeError("application error")
    with db.read() as conn:
        assert [row["name"] for row in conn.execute("SELECT name FROM items")] == ["Office chair"]
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("DELETE FROM items")
    db.prepare()  # idempotent on a populated database

def test_unreadable_store_files_report_utf8_and_allow_retry(project, monkeypatch, capsys):
    from core.accounts import Accounts
    from main import main

    root, data = project
    monkeypatch.setattr("core.config.resources", lambda: root)
    db = database(project)
    db.prepare()
    with db.write() as conn:
        conn.execute("INSERT INTO items(name) VALUES ('preserved')")
    (data / "settings.toml").write_text('[features]\nauthentication=true\n[authentication]\nmode="accounts"\n')
    accounts = Accounts(load_settings(data_dir=data))
    accounts.setup("admin", "Synthetic-password-for-tests")
    for store in (accounts, db):
        if store is db:
            (data / "settings.toml").write_text("[features]\ndatabase=true\n")
        original = store.marker.read_bytes()
        store.marker.write_bytes(b"\xff")
        assert main(["--backup", "--data-dir", str(data)]) == 2
        error = capsys.readouterr().err
        assert store.marker.name in error and "UTF-8" in error
        assert store.marker.read_bytes() == b"\xff"
        store.marker.write_bytes(original)
        assert store.backup().exists()
    (db.migrations_dir / "0002_change.sql").write_text("UPDATE items SET name='updated';")
    pending = db.migrations_dir / "0003_change.sql"
    pending.write_bytes(b"\xff")
    with pytest.raises(ConfigError, match="UTF-8.*0003_change"):
        database(project).prepare()
    with db.read() as conn:
        assert conn.execute("SELECT name FROM items").fetchone()[0] == "preserved"
    pending.write_text("SELECT 1;")
    database(project).prepare()


def test_factory_does_not_create_db(project):
    root, data = project
    settings = load_settings(root=root, data_dir=data)
    app = create_app(settings)
    assert not (data / "app.sqlite").exists()
    with app.app_context():
        assert get_database().path == data / "app.sqlite"

def test_migration_rollback_and_stale_writer_rejection(project):
    db = database(project)
    db.prepare()
    with db.write() as conn:
        conn.execute("INSERT INTO items(name) VALUES ('preserved')")
    root, _ = project
    migration = root / "app" / "migrations" / "0002_upgrade.sql"
    migration.write_text("ALTER TABLE items ADD COLUMN notes TEXT;\nTHIS IS NOT SQL;", encoding="utf-8")
    with patch("core.server.create_server") as listen:
        with pytest.raises(sqlite3.Error):
            run(db.settings)
        listen.return_value.run.assert_not_called()
        listen.return_value.close.assert_called_once()
    with db.read() as conn:
        assert [r["name"] for r in conn.execute("SELECT name FROM items")] == ["preserved"]
        assert [r["name"] for r in conn.execute("PRAGMA table_info(items)")] == ["id", "name"]
    migration.write_text("ALTER TABLE items ADD COLUMN notes TEXT;", encoding="utf-8")
    updated = database(project)
    with patch("core.server.create_server", side_effect=OSError("busy")), pytest.raises(OSError, match="busy"):
        run(updated.settings)
    with db.read() as conn:
        assert conn.execute("SELECT name FROM items").fetchone()[0] == "preserved"
    with patch("core.server.create_server"):
        run(updated.settings)
    with updated.read() as conn:
        assert [r["name"] for r in conn.execute("SELECT name FROM items")] == ["preserved"]
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 2
    with pytest.raises(ConfigError):
        with db.write():
            pass

def test_transaction_control_in_migration_rejected(project):
    db = database(project)
    db.prepare()
    root, _ = project
    (root / "app" / "migrations" / "0002_bad.sql").write_text("ALTER TABLE items ADD COLUMN notes TEXT; COMMIT;", encoding="utf-8")
    with pytest.raises(sqlite3.Error):
        database(project).prepare()
    with db.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1

def test_missing_database_and_filename_change_fail(project):
    db = database(project)
    db.prepare()
    db.path.unlink()
    with pytest.raises(ConfigError, match="missing"):
        db.prepare()
    assert not db.path.exists()
    root, data = project
    (data / "settings.toml").write_text('[features]\ndatabase=true\n[database]\nfilename="other.sqlite"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="filename differs"):
        database(project).prepare()
    assert not (data / "other.sqlite").exists()

def test_unrelated_database_not_overwritten(project):
    db = database(project)
    conn = sqlite3.connect(db.path)
    try:
        conn.execute("CREATE TABLE unrelated(a)")
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(ConfigError, match="does not belong"):
        db.prepare()
    assert not db.marker.exists()

def test_backup_including_wal_and_independent_restore(project, tmp_path):
    db = database(project)
    db.prepare()
    writer = sqlite3.connect(db.path)
    try:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("INSERT INTO items(name) VALUES ('in WAL')")
        writer.commit()
        snapshot = db.backup()
        writer.execute("INSERT INTO items(name) VALUES ('after backup')")
        writer.commit()
    finally:
        writer.close()
    root, data = project
    restored = tmp_path / "restored"
    restored.mkdir()
    shutil.copyfile(snapshot, restored / db.path.name)
    for folder, expected in ((restored, ["in WAL"]), (data, ["in WAL", "after backup"])):
        (folder / "settings.toml").write_text("[features]\ndatabase=true\n[database]\nconfirm_creation=true\n")
        store = database((root, folder))
        with patch("core.server.create_server") as listen:
            run(store.settings, allow_prompt=False)
            listen.return_value.run.assert_called_once()
        with store.read() as conn:
            assert conn.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            assert [r["name"] for r in conn.execute("SELECT name FROM items ORDER BY id")] == expected

def test_confirmed_installation_recovers_interrupted_write_before_auth(project):
    _, data = project
    (data / "settings.toml").write_text("[features]\ndatabase=true\n[database]\nconfirm_creation=true\n")
    db = database(project)
    db.prepare()
    with db.write() as conn:
        conn.execute("INSERT INTO items(name) VALUES ('saved')")
    # Force dirty pages to disk, then interrupt the process before commit.
    subprocess.run([sys.executable, "-c", """
import os, sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
conn.execute("PRAGMA cache_size=2")
conn.execute("UPDATE items SET name='pending'")
conn.execute("INSERT INTO items(name) VALUES (?)", ("x" * 100000,))
os._exit(0)
""", str(db.path)], check=True)
    journal = Path(str(db.path) + "-journal")
    assert journal.is_file()
    lock = data / ".starter-setup.lock"

    def check_recovered(settings, *, allow_prompt):
        assert not allow_prompt and lock.is_dir()
        with db.read() as conn:
            assert [r["name"] for r in conn.execute("SELECT name FROM items")] == ["saved"]

    with patch("core.server.create_server") as listen, patch("core.server.first_run_auth", check_recovered):
        run(db.settings, allow_prompt=False)
        listen.return_value.run.assert_called_once()
    assert not lock.exists()


def test_failing_initial_migration_leaves_no_database(project):
    root, _ = project
    (root / "app" / "migrations" / "0001_initial.sql").write_text("CREATE TABLE test(x); ERROR;", encoding="utf-8")
    db = database(project)
    with pytest.raises(sqlite3.Error):
        db.prepare()
    assert not db.path.exists()
    assert not db.marker.exists()



def test_enable_uploads_on_existing_store(project):
    root, data = project
    db = database(project)
    db.prepare()
    with db.read() as conn:
        assert not conn.execute("PRAGMA table_info(starter_uploads)").fetchall()
    settings = data / "settings.toml"
    settings.write_text("[features]\nuploads=true\n")
    with pytest.raises(ConfigError, match="database"):
        database(project)
    settings.write_text("[features]\ndatabase=true\nuploads=true\n")
    enabled = database(project)
    create_app(enabled.settings)
    assert not (data / "uploads").exists()
    enabled.backup()  # Pre-upgrade backup must not require the new schema.
    enabled.prepare()
    assert (data / "uploads").is_dir()
    with enabled.read() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM starter_uploads").fetchone()[0] == 0


def test_upload_schema_precedes_app_migrations_and_detects_collisions(project):
    root, data = project
    (data / "settings.toml").write_text("[features]\ndatabase=true\nuploads=true\n")
    migration = root / "app/migrations/0002_links.sql"
    migration.write_text("CREATE TABLE links(file TEXT REFERENCES starter_uploads(id));\n"
                         "INSERT INTO links SELECT id FROM starter_uploads;")
    db = database(project)
    db.prepare()
    with db.write() as conn:
        conn.execute("ALTER TABLE starter_uploads RENAME COLUMN mime TO incompatible")
    with pytest.raises(ConfigError, match="starter_uploads"):
        db.prepare()


def test_upload_backup_from_disabled_store_and_restore(project, tmp_path):
    import hashlib
    from uuid import uuid4

    root, data = project
    settings = data / "settings.toml"
    settings.write_text("[features]\ndatabase=true\nuploads=true\n")
    db = database(project)
    db.prepare()
    files = [uuid4().hex for _ in range(3)]
    payload = b"tag,name\n001,Desk"
    with db.write() as conn:
        for index, file in enumerate(files):
            (data / "uploads" / file).write_bytes(payload)
            conn.execute("""INSERT INTO starter_uploads
                (id,path,name,mime,size,sha256,created_at,uploader,state,binding,entity_type,entity_id)
                VALUES (?,?, 'items.csv','text/csv',?,?, 1,'admin',?,?,?,?)""",
                (file, file, len(payload), hashlib.sha256(payload).hexdigest(),
                 "pending" if index == 2 else "committed", "draft" if index == 2 else None,
                 "item" if index == 0 else None, "1" if index == 0 else None))
    settings.write_text("[features]\ndatabase=true\n")
    snapshot = database(project).backup()
    sidecar = snapshot.with_suffix(".uploads")
    assert (sidecar / "COMPLETE").exists()
    assert not (sidecar / files[2]).exists()
    restored = tmp_path / "restored"
    restored.mkdir()
    shutil.copyfile(snapshot, restored / db.path.name)
    shutil.copytree(sidecar, restored / "uploads", ignore=shutil.ignore_patterns("COMPLETE"))
    (restored / "settings.toml").write_text("[features]\ndatabase=true\nuploads=true\n")
    copy = database((root, restored))
    copy.prepare()
    with copy.read() as conn:
        assert {r[0] for r in conn.execute("SELECT id FROM starter_uploads")} == set(files[:2])
    for file in files[:2]:
        assert (restored / "uploads" / file).read_bytes() == payload
    with db.read() as conn:
        assert conn.execute("SELECT count(*) FROM starter_uploads").fetchone()[0] == 3
    source = data / "uploads" / files[0]
    source.write_bytes(b"x" * len(payload))
    for _ in range(2):
        with pytest.raises(ConfigError, match="incomplete"):
            database(project).backup()
        source.unlink(missing_ok=True)
    assert list(snapshot.parent.glob("*.uploads/COMPLETE")) == [sidecar / "COMPLETE"]


def test_confirm_creation_rechecks_nested_nan_settings(project):
    root, data = project
    active = data / "settings.toml"
    active.write_text("[features]\ndatabase=true\n[database]\nconfirm_creation=true\n[app.settings]\na=nan\n")
    defaults = root / "app/defaults.toml"
    original = defaults.read_text(encoding="utf-8") + "\n[app.settings.extra]\nlimits = [{lower=nan}]\n"
    defaults.write_text(original, encoding="utf-8")
    db = database(project)

    def change_defaults():
        # A change outside the data folder can only be caught by comparing settings.
        defaults.write_text(original.replace("lower=nan", "lower=1.5"), encoding="utf-8")
        return "y"

    with patch("core.server.create_server") as listen, patch("core.security.interactive_console", return_value=True):
        with patch("builtins.input", side_effect=change_defaults), pytest.raises(ConfigError, match="Setup state changed"):
            run(db.settings)
        assert list(data.iterdir()) == [active]
        defaults.write_text(original, encoding="utf-8")
        with patch("builtins.input", return_value="y"):
            run(db.settings)
        assert db.path.is_file()
        listen.return_value.run.assert_called_once()


def test_confirm_creation_before_credentials_and_keep_restore_existing_only(project, monkeypatch, capsys):
    from main import main

    root, data = project
    monkeypatch.setattr("core.config.resources", lambda: root)
    monkeypatch.setattr("core.security.interactive_console", lambda: True)
    args = ["--data-dir", str(data), "--open-browser"]
    active = data / "settings.toml"
    active.write_text("[features]\ndatabase=true\nlogging=true\n[database]\nconfirm_creation=true\n")
    with patch("core.server.create_server") as listen, patch("core.server._launch_browser") as browser:
        with patch("builtins.input", return_value=""):
            assert main(args) == 2
        assert list(data.iterdir()) == [active]
        assert "app.sqlite" in capsys.readouterr().err
        with patch("builtins.input", return_value=" YES "):
            assert main(args) == 0
        db = database(project)
        assert db.path.exists() and db.marker.exists()
        db.marker.unlink()
        listen.reset_mock()
        browser.reset_mock()
        with patch("core.server.first_run_auth", side_effect=lambda *a, **kw: db.path.unlink()):
            assert main(args) == 2
        assert "restore" in capsys.readouterr().err.lower()
        assert not db.path.exists() and not db.marker.exists()
        listen.return_value.close.assert_called_once()
        listen.return_value.run.assert_not_called()
        browser.assert_not_called()


@pytest.mark.parametrize("mode", ["password", "accounts"])
def test_password_provisioning_and_confirmation_are_separate(project, mode, monkeypatch, capsys):
    from main import main

    root, data = project
    monkeypatch.setattr("core.config.resources", lambda: root)
    monkeypatch.setattr("core.security.interactive_console", lambda: True)
    args = ["--data-dir", str(data)]
    active = data / "settings.toml"
    active.write_text(f'[features]\ndatabase=true\nauthentication=true\n[authentication]\nmode="{mode}"\n'
                      '[database]\nconfirm_creation=true\n')
    lock = data / ".starter-setup.lock"

    def password():
        assert lock.is_dir()
        assert main(args + ["--set-password"]) == 2
        return "Synthetic-password-for-tests"

    with patch("core.server.create_server"), patch("core.security._read_password", side_effect=password) as prompt:
        assert main(args + ["--set-password"]) == 0
        assert not lock.exists() and not (data / "app.sqlite").exists()
        if mode == "accounts":
            # A closed WAL store can gain sidecars even on a read-only SQLite open.
            conn = sqlite3.connect(data / ".starter-accounts.sqlite")
            try:
                assert conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
            finally:
                conn.close()
        before = {p: p.read_bytes() for p in data.iterdir()}
        assert main(args + ["--check-config"]) == 0
        assert before == {p: p.read_bytes() for p in data.iterdir()}
        assert main(args + ["--non-interactive"]) == 2
        assert "incomplete" in capsys.readouterr().err
        assert before == {p: p.read_bytes() for p in data.iterdir()}
        with patch("builtins.input", return_value="y"):
            assert main(args) == 0
        assert main(args + ["--non-interactive"]) == 0
        prompt.assert_called_once()
    assert not lock.exists() and (data / "app.sqlite").is_file()


def test_config_check_preserves_pending_account_wal(project, capsys):
    from core.accounts import Accounts
    from main import main

    _, data = project
    (data / "settings.toml").write_text('[features]\nauthentication=true\n[authentication]\nmode="accounts"\n')
    store = Accounts(load_settings(data_dir=data))
    store.setup("admin", "Synthetic-password-for-tests")
    # Leave a committed change in the WAL without a final checkpoint.
    subprocess.run([sys.executable, "-c", """
import os, sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
assert conn.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
conn.execute("UPDATE accounts SET notes='saved'")
conn.commit()
os._exit(0)
""", str(store.path)], check=True)
    args = ["--data-dir", str(data)]

    def files():
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in data.iterdir()}

    for remove_shm in (False, True):
        if remove_shm:
            Path(str(store.path) + "-shm").unlink()
        before = files()
        assert main(args + ["--check-config"]) == 2
        assert "normal startup" in capsys.readouterr().err
        assert files() == before
    with patch("core.server.create_server"):
        assert main(args + ["--non-interactive"]) == 0
    conn = sqlite3.connect(store.path)
    try:
        assert conn.execute("SELECT notes FROM accounts").fetchall() == [("saved",)]
    finally:
        conn.close()


def test_fresh_setup_rechecks_state_and_preserves_partial_files(project, monkeypatch, capsys):
    from main import main

    root, data = project
    monkeypatch.setattr("core.config.resources", lambda: root)
    monkeypatch.setattr("core.security.interactive_console", lambda: True)
    args = ["--data-dir", str(data)]
    with (root / "app/defaults.toml").open("a") as file:
        file.write("\n[features]\ndatabase=true\nlogging=true\n[database]\nconfirm_creation=true\n")
    active = data / "settings.toml"
    shutil.rmtree(data)
    lock = data / ".starter-setup.lock"

    def competitor():
        data.mkdir()
        active.write_text("[server]\nport=5100\n")
        return "y"

    with patch("core.server.create_server", side_effect=OSError("busy")), patch("builtins.input") as ask:
        assert main(args) == 2
        assert not data.exists()
        ask.assert_not_called()
    with patch("core.server.create_server") as listen:
        with patch("builtins.input", side_effect=competitor):
            assert main(args) == 2
        assert list(data.iterdir()) == [active] and "5100" in active.read_text()
        active.unlink()
        lock.mkdir()
        assert main(args) == 2 and lock.is_dir()
        assert ".starter-setup.lock" in capsys.readouterr().err
        lock.rmdir()
        with patch("builtins.input", return_value="y"), patch.object(Database, "_migrate", side_effect=sqlite3.Error("failed SQL")):
            assert main(args) == 2
        assert "failed SQL" in capsys.readouterr().err
        remaining = {p.name for p in data.iterdir()}
        assert remaining == {"settings.toml", ".initialized", "settings.example.toml"}
        with patch("builtins.input") as ask:
            assert main(args) == 2
            ask.assert_not_called()
        assert {p.name for p in data.iterdir()} == remaining
        listen.return_value.run.assert_not_called()
