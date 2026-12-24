"""Exercise the source initializer without importing installed packages."""
import html
import os
from pathlib import Path
import shutil
import subprocess
import sys

from core.config import example_text, load_settings
from create import source_files


ROOT = Path(__file__).resolve().parents[1]


def create(script, cwd, *args):
    return subprocess.run([sys.executable, "-I", "-S", script, *args], cwd=cwd,
                          capture_output=True, encoding="utf-8", errors="replace")


def test_offline_copy_has_its_own_identity(tmp_path):
    source = tmp_path / "source"
    for path in [Path("create.py"), *source_files()]:
        (source / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, source / path)
    (source / "app/settings.toml").write_text("private")
    (source / "app/static/secret.txt").write_text("private")
    (source / "run.sh").chmod(0o644)
    name = 'Πωλήσεις "Α" & <Β>'
    script = source / "create.py"
    assert create(script, tmp_path, source / "nested").returncode != 0
    assert not (source / "nested").exists()
    for folder in ("Office Orders", "Second"):
        result = create(script, tmp_path, folder, "--name", name)
        assert result.returncode == 0, result.stderr
    project = tmp_path / "Office Orders"
    first = load_settings(root=project)
    second = load_settings(root=tmp_path / "Second")
    assert first.data_dir != second.data_dir
    assert first.values["app"]["name"] == name
    assert (project / "settings.example.toml").read_text(encoding="utf-8") == example_text(first.defaults, root=project)
    index = (project / "app/static/index.html").read_text(encoding="utf-8")
    assert f'data-app="{first.values["app"]["id"]}"' in index
    assert index.count(html.escape(name)) == 3
    assert not any((project / f).exists() for f in (
        "app/settings.toml", "app/static/secret.txt", "tests", ".github/workflows/quality.yml", "create.py"))
    assert (project / "examples/inventory/app/defaults.toml").read_bytes() == (ROOT / "examples/inventory/app/defaults.toml").read_bytes()
    if os.name != "nt":
        assert os.access(project / "run.sh", os.X_OK)
        assert not os.access(source / "run.sh", os.X_OK)


def test_refuse_existing_destination_and_blank_name(tmp_path):
    script = ROOT / "create.py"
    target = tmp_path / "existing"
    target.mkdir()
    assert create(script, tmp_path, target).returncode != 0
    assert target.is_dir() and not list(target.iterdir())
    assert create(script, tmp_path, "empty-name", "--name", "   ").returncode != 0
    assert not (tmp_path / "empty-name").exists()
