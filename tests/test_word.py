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
