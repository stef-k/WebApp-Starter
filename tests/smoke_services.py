"""Extracted native binary: opt-in auth and database without recompilation."""
import http.cookiejar
import json
import re
import secrets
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
from pathlib import Path

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Synthetic-Password-For-Test-Only"

def check_unattended_setup(args, data):
    root = data.parent
    active = data / "settings.toml"
    initial = active.read_bytes()
    active.write_bytes(initial + b"[database]\nconfirm_creation=true\n")
    blocked = subprocess.run(args + ["--non-interactive"], cwd=root, stdin=subprocess.DEVNULL,
                             capture_output=True, timeout=15)
    assert blocked.returncode == 2 and b"app.sqlite" in blocked.stderr, blocked
    assert list(data.iterdir()) == [active]
    active.write_bytes(initial)
    # No default credential, no attempt to fetch hidden input in unattended CI.
    refused = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    assert refused.returncode == 2, refused.stderr
    scheduled = subprocess.run(args + ["--non-interactive"], cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    assert scheduled.returncode == 2 and b"local setup" in scheduled.stderr
    assert not (data / "auth.json").exists()
    assert not (data / "app.sqlite").exists()

def main():
    archives = list((ROOT / "release").glob("webapp-starter-*.zip" if sys.platform == "win32" else "webapp-starter-*.tar.gz"))
    assert len(archives) == 1, archives
    with tempfile.TemporaryDirectory(prefix="starter-services-") as work:
        root = Path(work)
        package = root / "Εφαρμογή test"
        package.mkdir()
        if sys.platform == "win32":
            with zipfile.ZipFile(archives[0]) as z:
                z.extractall(package)
        else:
            with tarfile.open(archives[0]) as z:
                z.extractall(package, filter="data")
        data = root / "my data"
        data.mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        (data / "settings.toml").write_text(f"[server]\nport={port}\nopen_browser=true\n[features]\nauthentication=true\ndatabase=true\n", encoding="utf-8")
        binary = package / ("webapp.exe" if sys.platform == "win32" else "webapp")
        args = [str(binary), "--data-dir", str(data)]
        check_unattended_setup(args, data)
        # Synthetic local-only fixture (the actual CLI set-password implementation is unit-tested).
        (data / "auth.json").write_text(json.dumps({
            "password_hash": generate_password_hash(PASSWORD, method="scrypt"),
            "session_key": secrets.token_hex(32),
        }), encoding="utf-8")
        process = subprocess.Popen(args + ["--non-interactive"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            origin = f"http://127.0.0.1:{port}"
            for _ in range(120):
                if process.poll() is not None:
                    raise AssertionError(process.stdout.read().decode(errors="replace"))
                try:
                    with opener.open(origin + "/", timeout=1) as response:
                        assert response.geturl().endswith("/login")
                        page = response.read().decode()
                    break
                except OSError:
                    time.sleep(.15)
            else:
                raise AssertionError("Authenticated server did not start")
            csrf = re.search(r'name="_csrf" value="([^"]+)"', page).group(1)
            with opener.open(origin + "/login", data=urllib.parse.urlencode({"password": PASSWORD, "_csrf": csrf}).encode(), timeout=6) as response:
                assert b"static homepage" in response.read()
            with opener.open(origin + "/admin", timeout=2) as response:
                assert b"Administrator area" in response.read()
            assert (data / "app.sqlite").exists()
            # Verify a consistent database snapshot via the actual packaged CLI.
            db = sqlite3.connect(data / "app.sqlite")
            try:
                db.execute("INSERT INTO items(name) VALUES ('synthetic office chair')")
                db.commit()
            finally:
                db.close()
            subprocess.run(args + ["--non-interactive", "--backup"], cwd=root, check=True, timeout=15)
            backups = list((data / "backups").glob("*.sqlite"))
            assert len(backups) == 1
            db = sqlite3.connect(backups[0])
            try:
                assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
                assert db.execute("SELECT name FROM items").fetchall() == [("synthetic office chair",)]
            finally:
                db.close()
        finally:
            process.terminate()
            try:
                process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
        # Confirm deletion of established DB fails closed, not a recreation.
        (data / "app.sqlite").unlink()
        refused = subprocess.run(args, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        assert refused.returncode == 2 and b"Configured database missing" in refused.stderr
        assert not (data / "app.sqlite").exists()
    print("Native optional-services smoke passed: authentication, initialized DB, backup and missing DB refusal.")

if __name__ == "__main__":
    main()

