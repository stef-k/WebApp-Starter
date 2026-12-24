from io import BytesIO

import pytest
from docx import Document
from flask import Flask
from werkzeug.http import parse_options_header

from core.word import WordExportError, create_document, download_document


def test_downloads_are_independent():
    app = Flask(__name__)
    filename = "Έλεγχος 1.DOCX"

    @app.get("/<label>")
    def export(label):
        document = create_document()
        document.add_heading(label, level=1)
        return download_document(document, filename)

    client = app.test_client()
    for label in ("first", "second"):
        response = client.get("/" + label)
        assert response.mimetype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        assert parse_options_header(response.headers["Content-Disposition"]) == ("attachment", {"filename": filename})
        document = Document(BytesIO(response.data))
        assert [p.text for p in document.paragraphs] == [label]
        assert document.paragraphs[0].style.name == "Heading 1"


def test_invalid_downloads_fail_before_response(monkeypatch):
    document = create_document()
    error = OSError("failed after a partial write")

    def fail_save(self, stream):
        stream.write(b"partial")
        raise error

    monkeypatch.setattr(type(document), "save", fail_save)
    with Flask(__name__).test_request_context():
        for name in (None, "", ".docx", "  .docx", "data.doc", "../x.docx", "x\\y.docx", "C:x.docx",
                     "a\n.docx", "a\x7f.docx", "a\x85.docx"):
            with pytest.raises(WordExportError, match="filename"):
                download_document(document, name)
        with pytest.raises(WordExportError) as exc:
            download_document(document, "report.docx")
        assert exc.value.__cause__ is error


@pytest.fixture
def documents(tmp_path):
    from core.bootstrap import create_app
    from core.config import load_settings

    app = create_app(load_settings(data_dir=tmp_path / "data"))
    folder = tmp_path / "data" / "documents"
    folder.mkdir(parents=True)
    with app.app_context():
        yield folder


@pytest.mark.parametrize("count", [0, 1, 3])
def test_inventory_template(documents, count):
    from pathlib import Path
    from core.word import render_docx

    original = (Path(__file__).resolve().parents[1] / "examples/inventory/inventory.docx").read_bytes()
    path = documents / "inventory.docx"
    path.write_bytes(original)
    title = "Λογιστήριο & <Office> {{ title }} {_{"
    rows = [dict(tag=f"{i:05}", name="Desk", location="A\r\nB" if i else "", status="Available") for i in range(count)]
    document = render_docx(path.name, dict(title=title, equipment=rows, show_note=bool(rows)))
    output = BytesIO()
    document.save(output)
    report = Document(output)
    assert path.read_bytes() == original
    note = ["Check equipment tags against the register."] if count else []
    assert [p.text for p in report.paragraphs] == [title, *note]
    table = report.tables[0]
    assert table.style.name == "Light Shading Accent 1"
    assert [[cell.text for cell in row.cells] for row in table.rows] == [
        ["Tag", "Name", "Location", "Status"], *[[row["tag"], "Desk", "A\nB" if i else "", "Available"] for i, row in enumerate(rows)]]
    if count:
        assert table.cell(1, 0).paragraphs[0].runs[0].bold


def test_template_requires_plain_data_and_defined_fields(documents):
    from core.word import render_docx

    path = documents / "data.docx"
    for content in (None, b"invalid"):
        if content:
            path.write_bytes(content)
        with pytest.raises(WordExportError):
            render_docx(path.name, {})
    template = Document()
    field = template.add_paragraph("{{ report.items }}")
    template.save(path)
    report = render_docx(path.name, {"report": {"items": "A&B"}})
    assert report.paragraphs[0].text == "A&B"
    for value in ({}, {"items": object()}, {"items": "A\x01B"}, {"items": "A\x00B"}):
        with pytest.raises(WordExportError):
            render_docx(path.name, {"report": value})
    for marker in ("{% if broken %}", "{{ range }}"):
        field.text = marker
        template.save(path)
        with pytest.raises(WordExportError) as error:
            render_docx(path.name, {})
        assert error.value.__cause__


def test_templates_stay_in_documents(documents):
    from core.word import render_docx

    outside = documents.parent.parent / "outside.docx"
    Document().save(outside)
    with pytest.raises(WordExportError):
        render_docx("../../outside.docx", {})
    try:
        (documents / outside.name).symlink_to(outside)
    except OSError:
        pytest.skip("Creating symlinks requires additional permissions")
    with pytest.raises(WordExportError):
        render_docx(outside.name, {})
    documents.rename(documents.parent / "old")
    documents.symlink_to(documents.parent.parent, target_is_directory=True)
    with pytest.raises(WordExportError):
        render_docx(outside.name, {})


def test_deferred_report_is_bound_to_each_template(documents):
    from PIL import Image
    from core.word import render_docx, richtext_to_docx

    uid = "21a2d8abf4194e3ba8ff7000072fdec2"
    source = BytesIO()
    Image.new("RGB", (80, 40), "green").save(source, "WEBP")
    html = f'<p>Α &amp; &lt;B&gt; {{_{{<img data-upload-id="{uid}" width="96"></p>'
    findings = richtext_to_docx(html, resolve_image=lambda key: source.getvalue() if key == uid else None)
    template = Document()
    template.add_paragraph("{{ title }}")
    template.add_paragraph("{{p findings }}")
    template.add_paragraph("Signature")
    title = "<b>Α & Β</b>"
    for header in ("First", "Second"):
        template.sections[0].header.paragraphs[0].text = header
        path = documents / "report.docx"
        template.save(path)
        original = path.read_bytes()
        result = render_docx(path.name, {"title": title, "findings": findings})
        output = BytesIO()
        result.save(output)
        report = Document(output)
        assert path.read_bytes() == original
        assert report.sections[0].header.paragraphs[0].text == header
        assert [p.text for p in report.paragraphs] == [title, "Α & <B> {_{", "", "Signature"]
        assert len(report.inline_shapes) == 1
        assert any(part.content_type == "image/png" for part in report.part.related_parts.values())

    empty = render_docx(path.name, {"title": title, "findings": richtext_to_docx("")})
    assert [p.text for p in empty.paragraphs] == [title, "Signature"]
    with pytest.raises(WordExportError):
        render_docx(path.name, {"title": title, "findings": richtext_to_docx(html, resolve_image=lambda _: None)})


def test_rich_paragraph_spacing_and_marker(documents):
    from core.word import add_richtext, render_docx, richtext_to_docx

    html = "<p> </p><p><em>   </em></p>\n  <p>  <strong>Note</strong></p>"
    direct = Document()
    add_richtext(direct, html)
    path = documents / "notes.docx"
    template = Document()
    field = template.add_paragraph("{{p findings }}")
    template.save(path)
    context = {"findings": richtext_to_docx(html)}
    for result in (direct, render_docx(path.name, context)):
        output = BytesIO()
        result.save(output)
        paragraphs = Document(output).paragraphs
        assert [p.text for p in paragraphs] == [" ", "   ", "  Note"]
        assert paragraphs[1].runs[0].italic and paragraphs[2].runs[-1].bold

    field.text = "{{ findings }}"
    template.save(path)
    with pytest.raises(WordExportError):
        render_docx(path.name, context)
