"""Create and download editable Word documents without writing output files."""
from io import BytesIO
import unicodedata

from flask import current_app, send_file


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


def _plain_data(value):
    if type(value) is dict:
        return all(type(k) is str and _plain_data(v) for k, v in value.items())
    if type(value) is list:
        return all(_plain_data(item) for item in value)
    return type(value) in (str, bool, int, float)


def _template_environment():
    from jinja2 import Environment, StrictUndefined
    from markupsafe import Markup, escape

    class Fields(Environment):
        # A field named "items" must never resolve to the dictionary method.
        def getitem(self, obj, key):
            if isinstance(obj, dict):
                return obj[key] if key in obj else self.undefined(obj=obj, name=key)
            return super().getitem(obj, key)

        def getattr(self, obj, attribute):
            if isinstance(obj, dict):
                return self.getitem(obj, attribute)
            return super().getattr(obj, attribute)

    def literal(value):
        # docxtpl otherwise interprets escape markers like {_{ in inserted text.
        if type(value) is str and "_" in value:
            return escape(value).replace("_", Markup("&#95;"))
        return value

    environment = Fields(autoescape=True, undefined=StrictUndefined, finalize=literal)
    # Names like "range" must come from the supplied data too.
    environment.globals.clear()
    return environment


def render_docx(filename, context):
    """Fill a trusted documents/ template with plain fields in the current app."""
    from docxtpl import DocxTemplate

    _validate_filename(filename)
    folder = current_app.config["STARTER_DATA_DIR"] / "documents"
    try:
        path = (folder / filename).resolve(strict=True)
        if not path.is_relative_to(folder) or not path.is_file():
            raise ValueError("Expected a file inside documents")
        if type(context) is not dict or not _plain_data(context):
            raise ValueError("Pass a dictionary of plain fields")
        template = DocxTemplate(path)
        template.render(context, jinja_env=_template_environment())
        return template.docx
    except Exception as exc:
        # Keep template paths, XML parser errors and field details out of responses.
        raise WordExportError("Could not load or fill the Word template") from exc
