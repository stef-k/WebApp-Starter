"""Native standalone inventory archive smoke, including real HTTP CRUD and XLSX."""
import http.cookiejar
import io
import json
import re
import secrets
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from openpyxl import load_workbook
from werkzeug.security import generate_password_hash

from smoke_package import check_word_support

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "Synthetic-Password-For-Test-Only"

def extract_inventory(archive, root):
    package = root / "Εφαρμογή inventory"
    package.mkdir()
    if sys.platform == "win32":
        with zipfile.ZipFile(archive) as z:
            z.extractall(package)
    else:
        with tarfile.open(archive) as z:
            z.extractall(package, filter="data")
    bundled = (package / "settings.example.toml").read_text(encoding="utf-8")
    assert "Records per page on the inventory list, integer 1–100" in bundled
    assert '# "password" uses one administrator password; "accounts"' in bundled
    return package, bundled


def check_xlsx(opener, origin):
    with opener.open(origin + "/export?q=Office", timeout=10) as response:
        workbook = load_workbook(io.BytesIO(response.read()))
        try:
            rows = list(workbook.active.values)
            assert len(rows) == 3
            assert {row[0] for row in rows[1:]} == {"00123", "=1+1"}
            assert any(row[1] == "Edited desk" for row in rows[1:])
            assert all(cell.data_type == "s" for cell in workbook.active["A"])
        finally:
            workbook.close()


def check_csv_diagnostic(opener, origin, data):
    try:
        opener.open(origin + "/export.csv?q=Office", timeout=10)
    except urllib.error.HTTPError as error:
        assert error.code == 400
        page = error.read().decode()
    else:
        raise AssertionError("Expected formula-like text to prevent CSV export")
    log = (data / "logs/application.log").read_text(encoding="utf-8")
    ready, rejected = map(json.loads, log.splitlines())
    assert ready["result"] == "ready" and rejected["exception_type"] == "CsvExportError"
    assert rejected["reference"] in page and "Office" not in log and "=1+1" not in log


def check_ui_assets(get, login):
    base = ("bootstrap.min.css", "bootstrap.bundle.min.js", "starter.css", "theme.js", "editor-loader.js")
    for name in (*base, "editor.js", "editor-images.js", "tiptap.min.js"):
        path = f"/_starter/{name}"
        assert (path in login) == (name in base)
        assert get(path) == (ROOT / "core/ui" / name).read_bytes().decode()


def main(project=ROOT, check_documents=None):
    archives = list((project / "release").glob("inventory-example-*.zip" if sys.platform == "win32" else "inventory-example-*.tar.gz"))
    assert len(archives) == 1, archives
    with tempfile.TemporaryDirectory(prefix="inventory-smoke-") as work:
        root = Path(work)
        package, bundled = extract_inventory(archives[0], root)
        data = root / "stable data"
        data.mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        (data / "settings.toml").write_text(f"[server]\nport={port}\n[app.settings]\npage_size=1\n[features]\nlogging=true\n", encoding="utf-8")
        (data / "auth.json").write_text(json.dumps({"password_hash": generate_password_hash(PASSWORD, method="scrypt"), "session_key": secrets.token_hex(32)}), encoding="utf-8")
        binary = package / ("webapp.exe" if sys.platform == "win32" else "webapp")
        check_word_support(binary)
        args = [str(binary), "--data-dir", str(data), "--non-interactive"]
        process = subprocess.Popen(args, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            origin = f"http://127.0.0.1:{port}"
            def get(path):
                with opener.open(origin + path, timeout=6) as result:
                    return result.read().decode()
            def post(path, fields, expect=200):
                try:
                    with opener.open(origin + path, data=urllib.parse.urlencode(fields).encode(), timeout=6) as response:
                        assert response.status == expect
                        return response.read().decode()
                except urllib.error.HTTPError as error:
                    assert error.code == expect
                    return error.read().decode()
            def token(page):
                return re.search(r'name="_csrf" value="([^"]+)"', page).group(1)
            for _ in range(120):
                if process.poll() is not None:
                    raise AssertionError(process.stdout.read().decode(errors="replace"))
                try:
                    login = get("/")
                    assert "Administrator login" in login
                    break
                except OSError:
                    time.sleep(.15)
            else:
                raise AssertionError("Inventory server did not start")
            assert (data / "settings.example.toml").read_text(encoding="utf-8") == bundled
            check_ui_assets(get, login)
            home = post("/login", {"password":PASSWORD,"_csrf":token(login)})
            assert "No matching equipment" in home
            t = token(home)
            for tag in ("00123", "=1+1"):
                result = post("/items/new", {"_csrf":t,"tag":tag,"name":"Desk","location":"Office","status":"available"})
                assert "Equipment added." in result
            assert "Page 1 of 2" in get("/")
            assert "Page 2 of 2" in get("/?page=2")
            edited = post("/items/1/edit", {"_csrf":t,"tag":"00123","name":"Edited desk","location":"Office","status":"in_use","revision":"1"})
            assert "Equipment updated." in edited
            stale = post("/items/1/delete", {"_csrf":t,"revision":"1"}, expect=409)
            assert "Record has changed" in stale
            check_xlsx(opener, origin)
            check_csv_diagnostic(opener, origin, data)
            if check_documents:
                check_documents(opener, origin, data)
            assert "Delete equipment?" in get("/items/1/delete")
            assert "2 records" in get("/")
            assert "Equipment deleted." in post("/items/1/delete", {"_csrf":t,"revision":"2"})
            assert "1 record" in get("/")
        finally:
            process.terminate()
            try:
                process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
        # Backup from the delivered executable, not an ordinary file copy.
        subprocess.run(args + ["--backup"], cwd=root, check=True, timeout=15)
        assert len(list((data / "backups").glob("*.sqlite"))) == 1
        assert not (package / "inventory.sqlite").exists()
    print("Independent inventory native smoke passed: config, login, CRUD, stale delete, search, paginated XLSX and backup.")

if __name__ == "__main__":
    main()

