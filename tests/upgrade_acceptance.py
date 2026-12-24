"""Qualification: independently frozen v1 and synthetic v2, one stable data location.

The extra migration is a disposable test fixture, never part of a shipped app.
"""
from __future__ import annotations

import hashlib
import http.cookiejar
import json
import re
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from contextlib import closing, contextmanager
from pathlib import Path

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Synthetic-Password-For-Test-Only"
FIXTURE_MIGRATION = """
-- Test only: successful additive migration, plus an intentionally failing
-- data-dependent guard to prove real packaged transactional rollback.
ALTER TABLE equipment ADD COLUMN review_notes TEXT NOT NULL DEFAULT '';
CREATE TABLE upgrade_test_guard(ok INTEGER NOT NULL CHECK(ok=1));
INSERT INTO upgrade_test_guard(ok)
SELECT CASE WHEN EXISTS(SELECT 1 FROM equipment WHERE tag_key='block-upgrade') THEN 0 ELSE 1 END;
DROP TABLE upgrade_test_guard;
"""

def extract(archive, directory):
    directory.mkdir()
    if sys.platform == "win32":
        with zipfile.ZipFile(archive) as z:
            z.extractall(directory)
    else:
        with tarfile.open(archive, "r:gz") as z:
            z.extractall(directory, filter="data")
    return directory / ("webapp.exe" if sys.platform == "win32" else "webapp")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def contents(directory):
    return {p.relative_to(directory).as_posix(): digest(p) for p in directory.rglob("*") if p.is_file()}

def build_candidate(stage):
    stage.mkdir()
    def ignore(directory, names):
        return [n for n in names if n == "__pycache__" or n.endswith(".pyc")]
    shutil.copytree(ROOT / "core", stage / "core", ignore=ignore)
    shutil.copytree(ROOT / "examples/inventory/app", stage / "app", ignore=ignore)
    (stage / "app" / "migrations" / "0002_upgrade_test.sql").write_text(FIXTURE_MIGRATION, encoding="utf-8")
    defaults = stage / "app" / "defaults.toml"
    original = defaults.read_text(encoding="utf-8")
    assert "page_size = 25" in original
    defaults.write_text(original.replace("page_size = 25", "page_size = 7"), encoding="utf-8")
    (stage / "scripts").mkdir()
    shutil.copy2(ROOT / "scripts/build.py", stage / "scripts/build.py")
    for name in ("LICENSE", "main.py", "run.sh", "run.cmd", "build.sh", "build.ps1"):
        shutil.copy2(ROOT / name, stage / name)
    shutil.copy2(ROOT / "examples/inventory/README.md", stage / "README.md")
    subprocess.run([sys.executable, str(stage / "scripts/build.py")], cwd=stage, check=True)
    archives = list((stage/"release").iterdir())
    assert len(archives) == 1
    return archives[0]

def command(binary, data, *options):
    return [str(binary), "--data-dir", str(data), "--non-interactive", *options]

@contextmanager
def serve(binary, data, cwd, port):
    argv = command(binary, data)
    proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    origin = f"http://127.0.0.1:{port}"
    def get(path):
        with opener.open(origin+path, timeout=6) as result:
            return result.read().decode()
    def post(path, fields):
        with opener.open(origin+path, data=urllib.parse.urlencode(fields).encode(), timeout=6) as result:
            return result.read().decode()
    def token(page):
        return re.search(r'name="_csrf" value="([^"]+)"', page).group(1)
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise AssertionError(proc.stdout.read().decode(errors="replace"))
            try:
                page=get("/")
                assert "Administrator login" in page
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError("Server startup timed out")
        page=post("/login", {"password":PASSWORD,"_csrf":token(page)})
        assert "Qualification Office" in page
        csrf=token(page)
        def add(tag, name):
            response=post("/items/new", {"_csrf":csrf, "tag":tag, "name":name, "location":"Office", "status":"available"})
            assert "Equipment added." in response
        yield get, add
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()

def db_status(path):
    with closing(sqlite3.connect(path)) as db:
        return (db.execute("PRAGMA user_version").fetchone()[0],
                [r[1] for r in db.execute("PRAGMA table_info(equipment)")],
                db.execute("SELECT tag,name,location,status,revision FROM equipment ORDER BY id").fetchall(),
                db.execute("PRAGMA quick_check").fetchone()[0])

def main():
    archives=list((ROOT/"release").glob("inventory-example-*.zip" if sys.platform=="win32" else "inventory-example-*.tar.gz"))
    assert len(archives)==1
    with tempfile.TemporaryDirectory(prefix="starter-upgrade-") as work:
        root=Path(work)
        candidate=build_candidate(root/"test-source")
        old_dir=root/"Version 1 παλιό"
        new_dir=root/"Version 2 νέο"
        old=extract(archives[0], old_dir)
        new=extract(candidate, new_dir)
        old_program, new_program=contents(old_dir), contents(new_dir)
        cwd=root/"outside program"; cwd.mkdir()
        data=root/"persistent δεδομένα"; data.mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        local=f'[server]\nport={port}\n[app]\nname="Qualification Office"\n[app.settings]\npage_size=1\n[database]\nfilename="equipment.sqlite"\n'
        (data/"settings.toml").write_text(local,encoding="utf-8")
        state={"password_hash":generate_password_hash(PASSWORD,method="scrypt"),"session_key":secrets.token_hex(32)}
        (data/"auth.json").write_text(json.dumps(state),encoding="utf-8")
        settings_hash, auth_hash = digest(data/"settings.toml"), digest(data/"auth.json")
        db=data/"equipment.sqlite"
        with serve(old,data,cwd,port) as (get,add):
            add("0007","Desk")
            add("0008","Desk")
            assert "Page 1 of 2" in get("/")
            subprocess.run(command(old,data,"--backup"),cwd=cwd,check=True,timeout=20)
        saved=list((data/"backups").glob("*.sqlite"))
        assert len(saved)==1
        snapshot=saved[0]; snapshot_hash=digest(snapshot)
        original=db_status(snapshot)
        assert original[0]==1 and len(original[2])==2 and original[3]=="ok"
        assert db_status(db)==original
        # An application default changes from 25 to 7, but the administrator's
        # page_size=1 remains effective. Regenerate the deleted reference copy.
        (data/"settings.example.toml").unlink()
        with serve(new,data,cwd,port) as (get,add):
            assert "Page 1 of 2" in get("/")
            upgraded=db_status(db)
            assert upgraded[0]==2 and "review_notes" in upgraded[1] and upgraded[2]==original[2]
            assert "page_size = 7" in (data/"settings.example.toml").read_text(encoding="utf-8")
            add("0009","Added after upgrade")
            assert "Page 1 of 3" in get("/")
        assert digest(data/"settings.toml")==settings_hash
        assert digest(data/"auth.json")==auth_hash
        upgraded_live=db_status(db)
        assert len(upgraded_live[2])==3 and upgraded_live[3]=="ok"
        # An old executable cannot write a newer schema.
        rejected=subprocess.run(command(old,data), cwd=cwd, capture_output=True, timeout=20)
        assert rejected.returncode==2 and b"Unsupported database schema version" in rejected.stderr
        assert db_status(db)==upgraded_live

        def separate_data(name):
            target=root/name;target.mkdir()
            shutil.copyfile(data/"settings.toml",target/"settings.toml")
            shutil.copyfile(data/"auth.json",target/"auth.json")
            shutil.copyfile(snapshot,target/"equipment.sqlite")
            return target

        restored=separate_data("independent restore")
        with serve(new,restored,cwd,port) as (get,add):
            assert "2 records" in get("/")
            assert db_status(restored/"equipment.sqlite")[2]==original[2]
        assert db_status(restored/"equipment.sqlite")[0]==2
        assert db_status(db)==upgraded_live and digest(snapshot)==snapshot_hash

        blocked=separate_data("failed upgrade")
        blocked_db=blocked/"equipment.sqlite"
        with closing(sqlite3.connect(blocked_db)) as conn:
            conn.execute("INSERT INTO equipment(tag,tag_key,name,location,status) VALUES(?,?,?,?,?)",("BLOCK-UPGRADE","block-upgrade","Fixture","","available"))
            conn.commit()
        prior=db_status(blocked_db)
        failed=subprocess.run(command(new,blocked),cwd=cwd,capture_output=True,timeout=20)
        assert failed.returncode==2 and b"CHECK constraint failed" in failed.stderr, failed.stderr
        assert db_status(blocked_db)==prior and "review_notes" not in prior[1]
        # Verify the original executable can still open the rolled-back data.
        with serve(old,blocked,cwd,port) as (get,add):
            assert "3 records" in get("/")
        assert db_status(blocked_db)==prior
        assert contents(old_dir)==old_program and contents(new_dir)==new_program
        assert db_status(db)==upgraded_live and digest(snapshot)==snapshot_hash
    print("Native two-version PASS: record/settings/auth preservation, reference regeneration, old-version refusal, separate restore, failed-migration rollback, unchanged program directories.")

if __name__=="__main__":
    main()

