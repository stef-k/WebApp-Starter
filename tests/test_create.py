"""Exercise the source initializer without importing installed packages."""
import html
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from core.config import ConfigError, example_text, initialize, load_settings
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
    locales = source / "app/locales"
    locales.mkdir()
    shutil.copyfile(source / "examples/locales/el.toml", locales / "el.toml")
    (locales / "fr.toml").hardlink_to(source / "examples/locales/el.toml")
    (locales / "EL.toml.bak").write_text("private")
    (source / "run.sh").chmod(0o644)
    name = 'Πωλήσεις "Α" & <Β>'
    script = source / "create.py"
    assert create(script, tmp_path, source / "nested").returncode != 0
    assert not (source / "nested").exists()
    for folder in ("Office Orders", "Second"):
        result = create(script, tmp_path, folder, "--name", name)
        assert result.returncode == 0, result.stderr
    project = tmp_path / "Office Orders"
    for resource in ("core/ui/table-search.js", "core/ui/feedback.js", "core/templates/components/feedback.html",
                     "core/ui/dialogs.js", "core/templates/components/dialogs.html"):
        assert (project / resource).is_file()
    assert list((project / "app/locales").iterdir()) == [project / "app/locales/el.toml"]
    assert (project / "app/locales/el.toml").read_bytes() == (project / "examples/locales/el.toml").read_bytes()
    (source / "app/defaults.toml").write_text('[app]\nlocale="fr"')
    with pytest.raises(ConfigError, match="Missing regular translation file: .*fr.toml"):
        load_settings(root=source, data_dir=tmp_path / "fresh")
    first = load_settings(root=project)
    second = load_settings(root=tmp_path / "Second")
    assert first.data_dir != second.data_dir
    assert first.defaults["features"]["logging"] is True
    shared = tmp_path / "deployment"
    initialize(load_settings(root=project, data_dir=shared))
    before = {f.name: f.read_bytes() for f in shared.iterdir()}
    with pytest.raises(ConfigError, match="another application"):
        load_settings(root=second.resource_dir, data_dir=shared)
    initialize(load_settings(root=project, data_dir=shared))
    assert {f.name: f.read_bytes() for f in shared.iterdir()} == before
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


def test_generated_release_requires_app_named_native_packages(tmp_path):
    project = tmp_path / "Orders"
    assert create(ROOT / "create.py", tmp_path, project).returncode == 0
    assert list((project / ".github/workflows").iterdir()) == [project / ".github/workflows/release.yml"]
    app_id = load_settings(root=project).defaults["app"]["id"]
    directory = tmp_path / "assets"
    directory.mkdir()
    command = [sys.executable, project / "scripts/prepare_release.py", "v1.0.0", directory, "--app"]
    for target in ("windows-x86_64.zip", "linux-x86_64.tar.gz", "linux-aarch64.tar.gz"):
        (directory / f"webapp-starter-{target}").write_bytes(b"broken")
    wrong_id = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert wrong_id.returncode and app_id in wrong_id.stderr
    for archive in list(directory.iterdir()):
        archive.rename(directory / archive.name.replace("webapp-starter", app_id))
    invalid = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert invalid.returncode and not (directory / "SHA256SUMS").exists()
    assert len(list(directory.glob(f"{app_id}-*"))) == 3
