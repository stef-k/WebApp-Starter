"""Reopen native Word output to check the editor subset and local images."""
from io import BytesIO

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.shared import Inches
from PIL import Image

from core.word import WordExportError, add_richtext, create_document


PHOTO = '<img data-upload-id="21a2d8abf4194e3ba8ff7000072fdec2" data-align="right" width="320">'


def test_append_structured_report():
    document = create_document()
    document.add_paragraph("Before")
    add_richtext(document, "")
    add_richtext(document, (
        '<h2 data-align="center">Έλεγχος &amp; &lt;A&gt;</h2>'
        '<blockquote><p><font color="red">A  <b><i><u><s>B</s></u></i></b></font><br>Γ</p></blockquote>'
        '<ol start="4"><li>\n<p>First</p>\n<ul><li>Part</li></ul></li><li>Next</li></ol>'
        '<ol><li>Restart</li></ol>'
        '<table><tr><th>Tag</th></tr><tr><td><p>00123</p></td></tr></table>'
    ))
    stream = BytesIO()
    document.save(stream)
    report = Document(stream)
    before, heading, quote, first, nested, second, restart = report.paragraphs
    assert before.text == "Before"
    assert heading.style.name == "Heading 2" and heading.alignment == Align.CENTER
    assert heading.text == "Έλεγχος & <A>"
    assert quote.style.name == "Quote" and quote.text == "A  B\nΓ"
    mark = quote.runs[1]
    assert mark.bold and mark.italic and mark.underline and mark.font.strike
    assert [p.text for p in (first, nested, second, restart)] == [
        "4. First", "• Part", "5. Next", "1. Restart"
    ]
    assert nested.paragraph_format.left_indent > first.paragraph_format.left_indent
    assert report.tables[0].cell(0, 0).paragraphs[0].runs[0].bold
    assert report.tables[0].cell(1, 0).text == "00123"


@pytest.mark.parametrize("mode, format_name", [("RGB", "WEBP"), ("CMYK", "JPEG")])
def test_link_and_image_keep_separate_layout(mode, format_name):
    document = create_document()
    image = BytesIO()
    Image.new(mode, (640, 320)).save(image, format=format_name)
    add_richtext(document, '<p><a href="/detail"><b>Εδώ</b></a>' + PHOTO + 'End</p>',
                 resolve_image=lambda uid: image.getvalue())
    stream = BytesIO()
    document.save(stream)
    report = Document(stream)
    link, photo, end = report.paragraphs
    assert link.hyperlinks[0].address == "/detail" and link.hyperlinks[0].runs[0].bold
    assert link.alignment != Align.RIGHT and photo.alignment == Align.RIGHT
    assert end.text == "End" and end.alignment != Align.RIGHT
    picture, = report.inline_shapes
    assert picture.width == Inches(320 / 96) and picture.height == picture.width // 2
    assert "image/png" in {part.content_type for part in report.part.related_parts.values()}


def test_phone_orientation_precedes_sizing():
    source = BytesIO()
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 degrees clockwise for display.
    Image.new("RGB", (640, 320)).save(source, "JPEG", exif=exif)
    document = create_document()
    add_richtext(document, PHOTO, resolve_image=lambda _: source.getvalue())
    picture, = document.inline_shapes
    assert picture.height == 2 * picture.width


def test_missing_or_unapproved_image_aborts_export():
    for resolver in (None, lambda uid: None, lambda uid: b"bad"):
        with pytest.raises(WordExportError):
            add_richtext(create_document(), PHOTO, resolve_image=resolver)
    with pytest.raises(WordExportError):
        add_richtext(create_document(), '<img src="https://example.invalid/file">')
    with pytest.raises(WordExportError):
        add_richtext(create_document(), f"<ol><li>One</li>{PHOTO}<li>Two</li></ol>")
    with pytest.raises(WordExportError):
        add_richtext(create_document(), f"<table><caption>{PHOTO}</caption><tr><td>A</td></tr></table>")
