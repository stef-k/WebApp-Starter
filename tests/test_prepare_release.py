import hashlib
from pathlib import Path
import pytest
from scripts.prepare_release import EXPECTED, prepare

def test_release_only_exact_artifacts_and_checksums(tmp_path):
    for app in ("webapp-starter", "inventory-example"):
        for target in ("windows-x86_64.zip", "linux-x86_64.tar.gz", "linux-aarch64.tar.gz"):
            name = f"{app}-{target}"
            (tmp_path / name).write_bytes(name.encode())
    prepare("v0.1.0", tmp_path)
    manifest=(tmp_path/"SHA256SUMS").read_text(encoding="ascii").splitlines()
    assert len(manifest)==6
    for line in manifest:
        checksum, name=line.split("  ",1)
        assert "-v0.1.0." in name
        assert hashlib.sha256((tmp_path/name).read_bytes()).hexdigest()==checksum
    assert len(list(tmp_path.iterdir()))==7

@pytest.mark.parametrize("tag", ["latest","v0.1","v0.1.0/unsafe","v0.1.0;command"])
def test_invalid_tag_cannot_mutate_files(tmp_path,tag):
    for name in EXPECTED:
        (tmp_path/name).touch()
    with pytest.raises(ValueError):
        prepare(tag,tmp_path)
    assert {p.name for p in tmp_path.iterdir()}==EXPECTED

def test_extra_artifact_refused(tmp_path):
    for name in EXPECTED|{"test-fixture.zip"}:
        (tmp_path/name).touch()
    with pytest.raises(ValueError):
        prepare("v0.1.0",tmp_path)
    assert {p.name for p in tmp_path.iterdir()}==EXPECTED|{"test-fixture.zip"}

