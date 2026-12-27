"""Test the executable from the extracted archive, independent of source CWD."""
import json
import os
import re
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


def exercise_server(args, cwd, port, expected, *, homepage=b"static homepage"):
    process = subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise AssertionError(process.stdout.read().decode(errors="replace"))
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                    home = response.read()
                    assert homepage in home
                break
            except OSError:
                time.sleep(.15)
        else:
            raise AssertionError("Server did not start")
        for name in ("bootstrap.min.css", "bootstrap.bundle.min.js", "starter.css", "theme.js",
                     "feedback.js", "dialogs.js", "confirm.js", "submit-once.js", "table-search.js"):
            path = f"/_starter/{name}"
            if name not in ("feedback.js", "dialogs.js", "confirm.js", "submit-once.js", "table-search.js"):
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

def extract(archive, package):
    package.mkdir()
    if sys.platform == "win32":
        with zipfile.ZipFile(archive) as z:
            z.extractall(package)
    else:
        with tarfile.open(archive) as z:
            z.extractall(package, filter="data")

    assert (package / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    for guide in [package / "README.md", *(package / "docs").glob("*.md")]:
        for link in re.findall(r"\]\(([^)#]+)", guide.read_text(encoding="utf-8")):
            if "://" not in link:
                assert (guide.parent / link).is_file(), (guide, link)


def check_launcher(directory, cwd, data):
    """Check that the wrapper forwards flags, quoted paths and both exit statuses."""
    env = os.environ.copy()
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env["PATH"]
    for flag, expected in (("--non-interactive", 0), ("--no-browser", 2)):
        if sys.platform == "win32":
            # cmd.exe /s strips the outer quotes. Preserve quotes around each path.
            command = f'cmd.exe /d /s /c ""{directory / "run.cmd"}" --data-dir "{data}" --check-config {flag}"'
        else:
            command = [str(directory / "run.sh"), "--data-dir", str(data), "--check-config", flag]
        result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=15)
        assert result.returncode == expected, result
        if expected:
            assert b"--no-browser" in result.stderr, result
        assert not data.exists()


def check_custom_paths():
    """Build the generated project with both resource roots under a custom parent."""
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        project = root / "Atlas"
        subprocess.run([sys.executable, ROOT / "create.py", project], check=True)
        check_launcher(project, root, root / "new data")
        (project / "docs/private.md").write_text("Local notes")
        app = project / "app"
        (app / "ui").mkdir()
        (app / "static").rename(app / "ui/public")
        (app / "templates").rename(app / "ui/views")
        with (app / "defaults.toml").open("a", encoding="utf-8") as defaults:
            defaults.write('\n[paths]\nstatic="ui/public"\ntemplates="ui/views"\n')
        home = app / "ui/public/index.html"
        home.write_text(home.read_text(encoding="utf-8").replace("static homepage", "custom homepage"),
                        encoding="utf-8")
        about = app / "ui/views/about.html"
        about.write_text(about.read_text(encoding="utf-8").replace("Dynamic example", "Custom About"),
                         encoding="utf-8")
        subprocess.run([sys.executable, "scripts/build.py"], cwd=project, check=True)
        archive, = (project / "release").iterdir()
        package = root / "package"
        extract(archive, package)
        check_launcher(package, root, root / "new data")
        assert not (package / "docs/private.md").exists()
        binary = package / ("webapp.exe" if sys.platform == "win32" else "webapp")
        exercise_server([binary, "--data-dir", root / "data"], root, 5003,
                        b"Custom About", homepage=b"custom homepage")
        log = root / "data/logs/application.log"
        assert json.loads(log.read_text(encoding="utf-8"))["result"] == "ready"


def main():
    archives = list((ROOT / "release").glob("webapp-starter-*.zip" if sys.platform == "win32" else "webapp-starter-*.tar.gz"))
    assert len(archives) == 1, archives
    with tempfile.TemporaryDirectory(prefix="starter-") as work:
        root = Path(work)
        package = root / "Εφαρμογή test"
        extract(archives[0], package)
        bundled = (package / "settings.example.toml").read_text(encoding="utf-8")
        assert '# "password" uses one administrator password; "accounts"' in bundled
        assert "Text shown on the dynamic About page" in bundled
        data = root / "stable δεδομένα"
        other = root / "unrelated cwd"
        other.mkdir()
        binary = package / ("webapp.exe" if sys.platform == "win32" else "webapp")
        check_word_support(binary)
        assert (package / "_internal/core/templates/components/dialogs.html").is_file()
        check_launcher(ROOT, other, data)
        check_launcher(package, other, data)
        # A completely fresh compiled app creates its editable settings itself.
        args = [str(binary), "--data-dir", str(data)]
        exercise_server(args, other, 5003, b"application-owned")
        assert not (data / "logs").exists()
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
    check_custom_paths()
    print("Extracted package smoke passed: independent CWD, runtime overrides, regeneration and fail-safe config.")

if __name__ == "__main__":
    main()

