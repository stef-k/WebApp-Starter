"""Test the executable from the extracted archive, independent of source CWD."""
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def check_word_support(binary):
    """Check stock builds where app code never imports the helper."""
    from PyInstaller.archive.readers import CArchiveReader

    modules = CArchiveReader(str(binary)).open_embedded_archive("PYZ.pyz").toc
    assert "core.word" in modules and "docx" in modules and "docxtpl" in modules
    assert (binary.parent / "_internal/docx/templates/default.docx").is_file()


def exercise_server(args, cwd, port, expected):
    process = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise AssertionError(process.stdout.read().decode(errors="replace"))
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                    home = response.read()
                    assert b"static homepage" in home
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError("Server did not start")
        for name in ("bootstrap.min.css", "bootstrap.bundle.min.js", "starter.css", "theme.js"):
            path = f"/_starter/{name}"
            assert path.encode() in home
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
                assert response.read() == (ROOT / "core/ui" / name).read_bytes()
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/about", timeout=2) as response:
            assert expected in response.read()
    finally:
        process.terminate()
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()

def main():
    archives = list((ROOT / "release").glob("webapp-starter-*.zip" if sys.platform == "win32" else "webapp-starter-*.tar.gz"))
    assert len(archives) == 1, archives
    with tempfile.TemporaryDirectory(prefix="starter-") as work:
        root = Path(work)
        package = root / "Εφαρμογή test"
        package.mkdir()
        if sys.platform == "win32":
            with zipfile.ZipFile(archives[0]) as z:
                z.extractall(package)
        else:
            with tarfile.open(archives[0]) as z:
                z.extractall(package, filter="data")
        bundled = (package / "settings.example.toml").read_text(encoding="utf-8")
        assert '# "password" uses one administrator password; "accounts"' in bundled
        assert "Text shown on the dynamic About page" in bundled
        data = root / "stable δεδομένα"
        other = root / "unrelated cwd"
        other.mkdir()
        binary = package / ("webapp.exe" if sys.platform == "win32" else "webapp")
        check_word_support(binary)
        if sys.platform == "win32":
            # cmd.exe /s strips the outer quotes. Preserve quotes around each
            # path so a launcher and data directory with spaces work.
            command = f'cmd.exe /d /s /c ""{package / "run.cmd"}" --data-dir "{data}" --check-config"'
            subprocess.run(command, cwd=other, check=True)
        else:
            subprocess.run([str(package / "run.sh"), "--data-dir", str(data), "--check-config"], cwd=other, check=True)
        assert not data.exists()
        # A completely fresh compiled app creates its editable settings itself.
        args = [str(binary), "--data-dir", str(data)]
        exercise_server(args, other, 5003, b"application-owned")
        assert (data / "settings.toml").exists()
        assert (data / "settings.example.toml").exists()
        assert (data / "settings.example.toml").read_text(encoding="utf-8") == bundled
        # Use an independently selected port and new runtime settings for restart.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        active = data / "settings.toml"
        active.write_text(f'[server]\nport={port}\n[app]\nname="Smoke test"\n[app.settings]\nabout_text="Changed at runtime"\n', encoding="utf-8")
        (data / "settings.example.toml").unlink()
        for attempt in range(2):
            exercise_server(args, other, port, b"Changed at runtime" if attempt == 0 else b"Changed again")
            assert (data / "settings.example.toml").read_text(encoding="utf-8") == bundled
            active.write_text(active.read_text(encoding="utf-8").replace("Changed at runtime", "Changed again"), encoding="utf-8")
            (data / "settings.example.toml").unlink()
        assert "Changed again" in active.read_text(encoding="utf-8")
        assert not (package / "settings.toml").exists()
        active.unlink()
        failed = subprocess.run(args + ["--check-config"], cwd=other, capture_output=True, timeout=10)
        assert failed.returncode == 2 and b"Missing settings.toml" in failed.stderr
    print("Extracted package smoke passed: independent CWD, runtime overrides, regeneration and fail-safe config.")

if __name__ == "__main__":
    main()

