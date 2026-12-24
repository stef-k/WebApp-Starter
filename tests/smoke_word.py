"""Build the documented Word route in a disposable inventory copy only."""
import subprocess
import sys
import tempfile
import urllib.request
from io import BytesIO
from pathlib import Path

from docx import Document

import smoke_inventory

ROOT = Path(__file__).resolve().parents[1]


def check_documents(opener, origin, data):
    url = origin + "/inspection.docx"
    with urllib.request.urlopen(url, timeout=6) as denied:
        assert denied.geturl().endswith("/login")
    with opener.open(url, timeout=10) as response:
        assert response.headers["Content-Disposition"] == "attachment; filename=inspection.docx"
        report = Document(BytesIO(response.read()))
    assert [p.text for p in report.paragraphs] == ["Inspection", "Λογιστήριο & Office <A>"]
    assert [c.text for c in report.tables[0].rows[0].cells] == ["Equipment", "00123"]


def main():
    with tempfile.TemporaryDirectory() as work:
        project = Path(work) / "reports"
        subprocess.run([sys.executable, ROOT / "create.py", project], check=True)
        guide = (project / "docs/development.md").read_text(encoding="utf-8")
        example = guide.split("## Word documents\n", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
        with (project / "examples/inventory/app/routes.py").open("a", encoding="utf-8") as routes:
            routes.write("\n" + example)
        subprocess.run([sys.executable, "scripts/build.py", "--example", "inventory"], cwd=project, check=True)
        smoke_inventory.main(project, check_documents)
    print("Extracted Word example passed, including anonymous denial and authenticated download.")


if __name__ == "__main__":
    main()
