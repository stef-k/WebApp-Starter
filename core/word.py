"""Create and download editable Word documents without writing output files."""
from io import BytesIO
import unicodedata

from flask import send_file


class WordExportError(ValueError):
    """The document cannot be exported with the requested name or content."""


def create_document():
    """Return a fresh native python-docx document, even outside Flask."""
    from docx import Document

    return Document()


def _validate_filename(filename):
    if (not isinstance(filename, str) or not filename.lower().endswith(".docx")
            or not filename[:-5].strip().strip(".")
            or any(c in '/\\:' or unicodedata.category(c) in {"Cc", "Cs"} for c in filename)):
        raise WordExportError("Supply a plain .docx filename without paths or control characters")


def download_document(document, filename):
    """Serialize a native document completely before returning a Flask attachment."""
    _validate_filename(filename)
    stream = BytesIO()
    try:
        document.save(stream)
    except Exception as exc:
        # XML serialization and ZIP packaging can fail independently.
        raise WordExportError("Could not save the Word document") from exc
    stream.seek(0)
    return send_file(stream, as_attachment=True, download_name=filename,
                     mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
