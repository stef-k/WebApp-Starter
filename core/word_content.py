"""Append the fixed, sanitized editor vocabulary to native Word documents."""
from io import BytesIO

from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.image.exceptions import UnrecognizedImageError
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, RGBColor
from lxml.html import fromstring

from .richtext import sanitize_html


_ALIGN = {"left": Align.LEFT, "right": Align.RIGHT, "center": Align.CENTER, "justify": Align.JUSTIFY}
_MARKS = {"strong": "bold", "em": "italic", "u": "underline", "s": "strike"}
_HEADINGS = {f"h{n}": f"Heading {n}" for n in range(1, 7)}


def _link(paragraph, run, href):
    # python-docx reads hyperlinks but does not yet expose a creation method.
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(href, RT.HYPERLINK, is_external=True))
    run.underline = True
    run.font.color.rgb = RGBColor.from_string("0563C1")
    link.append(run._r)
    paragraph._p.append(link)


def _png(image):
    stream = BytesIO()
    image.convert("RGBA").save(stream, format="PNG")
    stream.seek(0)
    return stream


def _picture(paragraph, node, resolve_image, available):
    from PIL import Image, ImageOps

    data = resolve_image(node.attrib["data-upload-id"]) if resolve_image else None
    if not isinstance(data, bytes):
        raise ValueError("An authorized image is required")
    stream = BytesIO(data)
    with Image.open(stream, formats=["JPEG", "PNG", "WEBP"]) as image:
        # Apply the same orientation as the browser before computing aspect ratio.
        if image.getexif().get(274, 1) != 1:
            ImageOps.exif_transpose(image, in_place=True)
            stream = _png(image)
        pixels = int(node.get("width", image.width))
        width = min(Inches(pixels / 96), available)
        height = round(width * image.height / image.width)
        run = paragraph.add_run()
        try:
            shape = run.add_picture(stream, width, height)
        except UnrecognizedImageError:
            # WebP and some JPEG variants (e.g. Adobe CMYK) need normalization.
            shape = run.add_picture(_png(image), width, height)
    if node.get("alt"):
        shape._inline.docPr.set("descr", node.get("alt"))


class _Writer:
    """Track the open paragraph while walking mixed text, inline marks and blocks."""

    def __init__(self, target, resolve_image, width, *, first=None):
        self.target = target
        self.resolve_image = resolve_image
        self.width = width
        self.first = first  # Word cells already contain a mandatory paragraph.
        self.current = None
        self.style = None
        self.align = None
        self.depth = 0
        self.label = ""

    @property
    def indent(self):
        return min(Inches(0.25 * self.depth), self.width // 2)

    def paragraph(self):
        if self.current is None:
            self.current = self.first or self.target.add_paragraph()
            self.first = None
            if self.style and self.style in self.current.part.document.styles:
                self.current.style = self.style
            self.current.alignment = self.align
            if self.depth:
                self.current.paragraph_format.left_indent = self.indent
            if self.label:
                self.current.add_run(self.label)
                self.label = ""
        return self.current

    def text(self, value, marks, href, inline):
        # Ignore source indentation between blocks, but keep nonbreaking spaces.
        if not value or (self.current is None and not inline and not value.strip(" \n\t\r")):
            return
        paragraph = self.paragraph()
        run = paragraph.add_run(value)
        for mark in marks:
            setattr(run.font, mark, True)
        if href:
            _link(paragraph, run, href)

    def contents(self, node, marks=frozenset(), href=None):
        number = int(node.get("start", "1")) if node.tag == "ol" else None
        inline = node.tag in ("p", "a") or node.tag in _HEADINGS or node.tag in _MARKS
        self.text(node.text, marks, href, inline)
        for child in node:
            tag = child.tag
            if tag == "li":
                self.current = None
                self.label = f"{number}. " if number is not None else "• "
                if number is not None:
                    number += 1
                self.contents(child, marks, href)
                if self.label:
                    self.paragraph()
                self.current = None
            elif tag in _MARKS:
                self.contents(child, marks | {_MARKS[tag]}, href)
            elif tag == "a":
                self.contents(child, marks, child.get("href"))
            elif tag == "br":
                self.paragraph().add_run().add_break()
            else:
                self.block(child, marks, href)
            self.text(child.tail, marks, href, inline)

    def block(self, node, marks, href):
        self.current = None
        style, align = self.style, self.align
        self.align = _ALIGN.get(node.get("data-align"))
        tag = node.tag
        if tag == "img":
            # A separate paragraph confines image alignment to the picture.
            _picture(self.paragraph(), node, self.resolve_image, self.width - self.indent)
        elif tag in ("ol", "ul"):
            self.list_items(node, marks, href)
        elif tag == "table":
            self.table(node)
        else:
            if tag == "blockquote":
                self.style = "Quote"
            elif tag in _HEADINGS:
                self.style = _HEADINGS[tag]
            if not len(node) and not node.text:
                self.paragraph()
            self.contents(node, marks, href)
        self.style, self.align = style, align
        self.current = None

    def list_items(self, node, marks, href):
        if self.label:  # Parent item starts directly with a nested list.
            self.paragraph()
        self.depth += 1
        # Saved HTML can also contain images or nested lists between items.
        self.contents(node, marks, href)
        self.depth -= 1

    def table(self, node):
        rows = [list(row) for row in node.xpath("./tr|./thead/tr|./tbody/tr|./tfoot/tr")]
        columns = max(map(len, rows), default=0)
        if not columns:
            return
        # A ragged HTML table can expand far beyond the original element count.
        if len(rows) * columns > 5000:
            raise ValueError("The rectangular table is too large")
        table = self.target.add_table(rows=len(rows), cols=columns)
        if "Table Grid" in table.part.document.styles:
            table.style = "Table Grid"
        for row, source in zip(table.rows, rows):
            for cell, html in zip(row.cells, source):
                writer = _Writer(cell, self.resolve_image, cell.width or self.width // columns,
                                 first=cell.paragraphs[0])
                writer.contents(html, {"bold"} if html.tag == "th" else set())


def append_content(document, html, resolve_image):
    """Render a sanitized fragment using the destination document's own parts."""
    clean = sanitize_html(html)
    if "<table>" in clean:
        # Removing unsupported wrappers such as caption can leave images outside
        # cells. Let the HTML5 parser move that content before the table.
        clean = sanitize_html(clean)
    if clean:
        root = fromstring("<div>" + clean + "</div>")
        _Writer(document, resolve_image, document._block_width).contents(root)
