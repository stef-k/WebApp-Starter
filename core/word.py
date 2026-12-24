"""Create and download editable Word documents without writing output files."""
from copy import deepcopy
from dataclasses import dataclass
from io import BytesIO
from typing import Callable
import unicodedata

from flask import current_app, send_file

from .export_data import INVALID_XML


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


def add_richtext(document, html: str, *, resolve_image=None) -> None:
    """Append sanitized report content. Discard the document if conversion fails."""
    from .word_content import append_content

    try:
        append_content(document, html, resolve_image)
    except Exception as exc:
        raise WordExportError("Could not export the formatted content or its images.") from exc


@dataclass(frozen=True)
class _RichText:
    html: str
    resolve_image: Callable[[str], bytes | None] | None


def richtext_to_docx(html: str, *, resolve_image=None) -> _RichText:
    """Defer conversion for a dedicated {{p field }} in a trusted DOCX template."""
    return _RichText(html, resolve_image)


def _subdocument(template, value):
    from docx.document import Document
    from docx.oxml import OxmlElement
    from markupsafe import Markup

    # A separate body shares the template's styles, links and image relationships.
    # Copy the page geometry for sizing, but never insert a new section break.
    master = template.get_docx()
    root = OxmlElement("w:document")
    body = OxmlElement("w:body")
    root.append(body)
    section = master.element.body.sectPr
    if section is not None:
        body.append(deepcopy(section))
    else:
        body.get_or_add_sectPr()
    add_richtext(Document(root, master.part), value.html, resolve_image=value.resolve_image)
    body.remove(body.sectPr)
    # Only python-docx output crosses the XML boundary. Protect literal docxtpl escapes.
    xml = "".join(template.xml_to_string(block) for block in body)
    return Markup(xml.replace("{_", "{&#95;").replace("}_", "}&#95;").replace("%_", "%&#95;"))


def _plain_data(value):
    if type(value) is dict:
        return all(type(k) is str and not INVALID_XML.search(k) and _plain_data(v) for k, v in value.items())
    if type(value) is list:
        return all(_plain_data(item) for item in value)
    if type(value) is str:
        return not INVALID_XML.search(value)
    return type(value) in (bool, int, float, _RichText)


def _template_environment(template):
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
        if type(value) is _RichText:
            return _subdocument(template, value)
        if type(value) is str:
            # docxtpl interprets CR and LF separately, and {_{ as an escape.
            value = value.replace("\r\n", "\n").replace("\r", "\n")
            if "_" in value:
                return escape(value).replace("_", Markup("&#95;"))
        return value

    environment = Fields(autoescape=True, undefined=StrictUndefined, finalize=literal)
    # Names like "range" must come from the supplied data too.
    environment.globals.clear()
    return environment


def render_docx(filename, context):
    """Fill a trusted documents/ template with plain fields and explicit rich paragraphs."""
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
        template.render(context, jinja_env=_template_environment(template))
        # A scalar marker wraps rich blocks in a text run that readers silently skip.
        if template.docx.element.xpath("//w:t/w:p | //w:t/w:tbl"):
            raise ValueError("Use a standalone {{p field }} for rich content")
        return template.docx
    except Exception as exc:
        # Keep template paths, XML parser errors and field details out of responses.
        raise WordExportError("Could not load or fill the Word template") from exc
