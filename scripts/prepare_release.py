"""Validate and name the qualified release archives; no network or publication."""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

EXPECTED = {
    f"{app}-{target}.{ext}"
    for app in ("webapp-starter","inventory-example")
    for target, ext in (("windows-x86_64", "zip"), ("linux-x86_64", "tar.gz"), ("linux-aarch64", "tar.gz"))
}

def prepare(tag: str, directory: Path) -> None:
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-[A-Za-z0-9][A-Za-z0-9.-]*)?", tag):
        raise ValueError("Release tag must be vMAJOR.MINOR.PATCH with an optional prerelease suffix")
    observed = {p.name for p in directory.iterdir()}
    if observed != EXPECTED or not all((directory/name).is_file() and not (directory/name).is_symlink() for name in EXPECTED):
        raise ValueError(f"Expected exactly {len(EXPECTED)} qualified native archives; found {sorted(observed)}")
    output=[]
    for name in sorted(EXPECTED):
        stem, suffix = (name[:-7], ".tar.gz") if name.endswith(".tar.gz") else (name[:-4], ".zip")
        new=f"{stem}-{tag}{suffix}"
        path=directory/name
        # The input directory contains only the exact verified native artifacts.
        path.rename(directory/new)
        checksum=hashlib.sha256((directory/new).read_bytes()).hexdigest()
        output.append(f"{checksum}  {new}")
    (directory/"SHA256SUMS").write_text("\n".join(output)+"\n", encoding="ascii", newline="\n")

if __name__=="__main__":
    if len(sys.argv)!=3:
        raise SystemExit("usage: prepare_release.py VERSION DIRECTORY")
    prepare(sys.argv[1],Path(sys.argv[2]))

