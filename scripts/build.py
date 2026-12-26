"""Native package builder; only known program resources go into the archive."""
from __future__ import annotations

import platform
import argparse
import shutil
import subprocess
import sys
import tempfile
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.config import example_text, load_settings  # noqa: E402
from core.locales import declared_locales, read_overrides  # noqa: E402


def copy_guides(package: Path) -> None:
    """Include only the documented offline files shared with the initializer."""
    # The standalone inventory build has its own README and no guide directory.
    if (ROOT / "docs").is_dir():
        for name in (ROOT / "scripts/guides.txt").read_text(encoding="utf-8").split():
            guide = ROOT / "docs" / name
            if not guide.is_relative_to(ROOT / "docs") or guide.resolve(strict=True) != guide or not guide.is_file():
                raise ValueError(f"Expected a regular guide file: {guide}")
            target = package / "docs" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(guide, target)


def main():
    parser = argparse.ArgumentParser(description="Build a native web app package")
    parser.add_argument("--example", choices=["inventory"], help="Build an independent demonstration from the starter")
    args = parser.parse_args()
    if args.example:
        from build_example import main as build_example
        build_example()
        return
    # Validate exactly the defaults we package, independent of any local overrides.
    with tempfile.TemporaryDirectory() as empty:
        settings = load_settings(root=ROOT, data_dir=Path(empty).resolve())
    app_id = settings.defaults["app"]["id"]
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
        "--onedir", "--name", "webapp", "--paths", str(ROOT),
        # Pillow auto-collects a large AVIF decoder unused by the supported formats.
        "--exclude-module", "PIL.AvifImagePlugin",
        "--hidden-import", "core.word", "--collect-data", "docx",
        "--distpath", str(ROOT / "dist"), "--workpath", str(ROOT / "build" / "freeze"),
        "--specpath", str(ROOT / "build"), str(ROOT / "main.py"),
    ]
    paths = settings.defaults["paths"]
    for path in declared_locales(ROOT):
        read_overrides(path)
        command += ["--add-data", f"{path}:app/locales"]
    resources = ("core/defaults.toml", "core/english.toml", "core/templates", "core/ui", "app/defaults.toml",
                 "app/settings-help.toml", "app/migrations",
                 Path("app") / paths["static"], Path("app") / paths["templates"])
    for relative in resources:
        source = ROOT / relative
        if source.exists():
            destination = Path(relative).parent if source.is_file() else Path(relative)
            command += ["--add-data", f"{source}:{destination.as_posix()}"]
    subprocess.run(command, cwd=ROOT, check=True)
    package = ROOT / "dist" / "webapp"
    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    for name in ("LICENSE", "README.md", "run.cmd" if sys.platform == "win32" else "run.sh"):
        shutil.copy2(ROOT / name, package / name)
    copy_guides(package)
    if sys.platform != "win32":
        (package / "run.sh").chmod(0o755)
    (package / "settings.example.toml").write_text(example_text(settings.defaults, root=ROOT), encoding="utf-8", newline="\n")
    system = "windows" if sys.platform == "win32" else "linux"
    arch = platform.machine().lower().replace("amd64", "x86_64")
    if system == "windows":
        archive = release / f"{app_id}-{system}-{arch}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
            for file in sorted(package.rglob("*")):
                if file.is_file():
                    out.write(file, file.relative_to(package).as_posix())
    else:
        archive = release / f"{app_id}-{system}-{arch}.tar.gz"
        with tarfile.open(archive, "w:gz") as out:
            for file in sorted(package.iterdir()):
                out.add(file, arcname=file.name)
    print(f"Built {archive}")

if __name__ == "__main__":
    main()

