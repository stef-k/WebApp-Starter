"""Validate and name native archives without network access or publication."""
from __future__ import annotations

import argparse
import gzip
import hashlib
from pathlib import Path
import re
import tarfile
import zipfile


TARGETS = ("windows-x86_64.zip", "linux-x86_64.tar.gz", "linux-aarch64.tar.gz")
EXPECTED = {f"{app}-{target}" for app in ("webapp-starter", "inventory-example") for target in TARGETS}


def validate_tag(tag: str) -> None:
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[A-Za-z0-9][A-Za-z0-9.-]*)?", tag, re.ASCII):
        raise ValueError("Release tag must be vMAJOR.MINOR.PATCH with an optional prerelease suffix")


def application_id() -> str:
    """Read the identity from this revision, independently of artifact names."""
    import tomllib

    defaults = Path(__file__).resolve().parents[1] / "app" / "defaults.toml"
    app_id = tomllib.loads(defaults.read_text(encoding="utf-8"))["app"]["id"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", app_id):
        raise ValueError("Invalid app.id in app/defaults.toml")
    return app_id


def validate_package(path: Path, app_id: str) -> None:
    """Check PyInstaller's onedir layout and reference without extracting files."""
    import tomllib

    required = {"LICENSE", "README.md", "settings.example.toml", "_internal/base_library.zip",
                "_internal/core/defaults.toml", "_internal/core/english.toml", "_internal/app/defaults.toml"}
    if path.suffix == ".zip":
        required.update(("webapp.exe", "run.cmd", "_internal/python312.dll"))
        with zipfile.ZipFile(path) as archive:
            corrupt = archive.testzip()
            if corrupt:
                raise ValueError(f"{path.name}: corrupt entry {corrupt}")
            files = {f.filename for f in archive.infolist() if f.file_size and not f.is_dir()}
            reference = archive.read("settings.example.toml") if "settings.example.toml" in files else b""
    else:
        required.update(("webapp", "run.sh", "_internal/libpython3.12.so.1.0"))
        with gzip.open(path) as stream, tarfile.open(fileobj=stream, mode="r:") as archive:
            files = {f.name for f in archive if f.isfile() and f.size}
            # Tar can stop at its end marker before gzip validates the footer.
            stream.read()
            reference = archive.extractfile("settings.example.toml").read() if "settings.example.toml" in files else b""
    if required - files:
        raise ValueError(f"{path.name}: missing or empty files {sorted(required - files)}")
    if not reference.startswith(b"#") or tomllib.loads(reference.decode()).get("app", {}).get("id") != app_id:
        raise ValueError(f"{path.name}: expected a commented settings reference for {app_id}")


def prepare(tag: str, directory: Path, *, app: bool = False) -> None:
    """Require the starter's six archives unless explicitly packaging a generated app."""
    validate_tag(tag)
    app_id = application_id() if app else None
    expected = {f"{app_id}-{target}" for target in TARGETS} if app else EXPECTED
    observed = {p.name for p in directory.iterdir()}
    if observed != expected or not all(p.is_file() and not p.is_symlink() for p in directory.iterdir()):
        raise ValueError(f"Expected exactly {sorted(expected)}; found {sorted(observed)}")
    if app:
        for name in sorted(expected):
            validate_package(directory / name, app_id)

    output = []
    for name in sorted(expected):
        stem, suffix = (name[:-7], ".tar.gz") if name.endswith(".tar.gz") else (name[:-4], ".zip")
        new = f"{stem}-{tag}{suffix}"
        path = (directory / name).rename(directory / new)
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        output.append(f"{checksum}  {new}")
    (directory / "SHA256SUMS").write_text("\n".join(output)+"\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--app", action="store_true", help="package the generated app only")
    args = parser.parse_args()
    prepare(args.version, args.directory, app=args.app)
