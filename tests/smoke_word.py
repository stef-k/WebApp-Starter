"""Build the documented uploads, rich text and Word routes in a disposable inventory copy only."""
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from functools import partial
from io import BytesIO
from pathlib import Path

from docx import Document

import smoke_inventory
import smoke_uploads

ROOT = Path(__file__).resolve().parents[1]


def check_documents(project, opener, origin, data):
    smoke_uploads.check_uploads(opener, origin)
    with opener.open(origin + "/formatted", timeout=6) as response:
        assert response.read().decode() == '<div class="richtext"><p><strong>Έλεγχος</strong></p></div>'
    url = origin + "/inspection.docx"
    with urllib.request.urlopen(url, timeout=6) as denied:
        assert denied.geturl().endswith("/login")
    with opener.open(url, timeout=10) as response:
        assert response.headers["Content-Disposition"] == "attachment; filename=inspection.docx"
        report = Document(BytesIO(response.read()))
    assert [p.text for p in report.paragraphs] == ["Inspection", "Λογιστήριο & Office <A>"]
    assert [c.text for c in report.tables[0].rows[0].cells] == ["Equipment", "00123"]

    url = origin + "/export.docx?q=00123"
    with urllib.request.urlopen(url, timeout=6) as denied:
        assert denied.geturl().endswith("/login")
    try:
        opener.open(url, timeout=10)
        raise AssertionError("Missing template should prevent download")
    except urllib.error.HTTPError as error:
        assert error.code == 500 and "Content-Disposition" not in error.headers
        assert str(data).encode() not in error.read()
    path = data / "documents/inventory.docx"
    path.parent.mkdir()
    path.write_bytes((project / "examples/inventory/inventory.docx").read_bytes())
    for title in ("Inventory", "Updated Inventory"):
        if title.startswith("Updated"):
            template = Document(path)
            template.paragraphs[0].text = "Updated {{ title }}"
            template.save(path)
        with opener.open(url, timeout=10) as response:
            report = Document(BytesIO(response.read()))
        assert report.paragraphs[0].text == title
        assert len(report.tables[0].rows) == 2
        assert report.tables[0].cell(1, 0).text == "00123"

    template = Document()
    template.sections[0].header.paragraphs[0].text = "Inspection"
    template.add_heading("{{ tag }}", level=1)
    template.add_paragraph("{{p findings }}")
    template.add_paragraph("Signature")
    template.save(path.with_name("report.docx"))
    for name in ("report", "report-template"):
        with opener.open(origin + f"/items/2/{name}.docx", timeout=10) as response:
            report = Document(BytesIO(response.read()))
        assert report.paragraphs[1].text == "Γραφείο"
        assert len(report.inline_shapes) == 1
        if name == "report-template":
            assert report.sections[0].header.paragraphs[0].text == "Inspection"
            assert report.paragraphs[-1].text == "Signature"


def main():
    with tempfile.TemporaryDirectory() as work:
        project = Path(work) / "reports"
        subprocess.run([sys.executable, ROOT / "create.py", project], check=True)
        smoke_uploads.install_example(project)
        guide = (project / "docs/development.md").read_text(encoding="utf-8")
        example = guide.split("## Word documents\n", 1)[1].split("```python\n", 1)[1].split("```", 1)[0]
        templates = (project / "docs/word-templates.md").read_text(encoding="utf-8")
        richtext = (project / "docs/richtext.md").read_text(encoding="utf-8").split("## Display in an HTML body", 1)[1]
        with (project / "examples/inventory/app/routes.py").open("a", encoding="utf-8") as routes:
            routes.write("\n" + richtext.split("```python\n", 1)[1].split("```", 1)[0])
            routes.write("\n" + example)
            routes.write("\n" + templates.split("```python\n", 1)[1].split("```", 1)[0])
        subprocess.run([sys.executable, "scripts/build.py", "--example", "inventory"], cwd=project, check=True)
        smoke_inventory.main(project, partial(check_documents, project))
    print("Extracted upload, rich text and Word examples passed.")


if __name__ == "__main__":
    main()
