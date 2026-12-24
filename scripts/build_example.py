"""Build the separate inventory app without changing the base template source."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "inventory"

def main():
    with tempfile.TemporaryDirectory(prefix="starter-inventory-") as work:
        stage = Path(work)
        def ignore(directory, names):
            return [n for n in names if n == "__pycache__" or n.endswith(".pyc")]
        shutil.copytree(ROOT / "core", stage / "core", ignore=ignore)
        shutil.copytree(EXAMPLE / "app", stage / "app", ignore=ignore)
        (stage / "scripts").mkdir()
        shutil.copy2(ROOT / "scripts" / "build.py", stage / "scripts" / "build.py")
        for name in ("LICENSE", "main.py", "run.sh", "run.cmd", "build.sh", "build.ps1"):
            shutil.copy2(ROOT / name, stage / name)
        shutil.copy2(EXAMPLE / "README.md", stage / "README.md")
        subprocess.run([sys.executable, str(stage / "scripts" / "build.py")], cwd=stage, check=True)
        dest = ROOT / "release"
        dest.mkdir(exist_ok=True)
        archives = list((stage / "release").iterdir())
        assert len(archives) == 1
        output = dest / archives[0].name
        shutil.copy2(archives[0], output)
        print(f"Built independent example {output}")

if __name__ == "__main__":
    main()

