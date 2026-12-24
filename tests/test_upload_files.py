"""Intake checks operate on the submitted bytes, before publishing files."""
from io import BytesIO
from uuid import uuid4
from zipfile import ZipFile

import pytest
from docx import Document
from openpyxl import Workbook
from PIL import Image
from werkzeug.datastructures import FileStorage

from core.upload_files import UploadError, upload_path, validate_upload


def submit(name, data):
    return validate_upload(FileStorage(BytesIO(data), name, content_type="text/plain", content_length=1))


def test_filename_and_size_use_actual_bytes():
    text = "όνομα,τιμή\r\nα,1".encode()
    assert submit("Στοιχεία.CSV", text) == ("Στοιχεία.CSV", "text/csv", text)
    for name in ("", "../x.csv", "x\\file.csv", "C:x.csv", "x\r.csv", ".csv", "x.exe"):
        with pytest.raises(UploadError):
            submit(name, text)
    for invalid in (b"", b"bad\x00data", b"non-utf8\xff"):
        with pytest.raises(UploadError):
            submit("x.csv", invalid)
    limit = b"a,b\n" * (10 * 1024 * 1024 // 4)
    assert submit("x.csv", limit)[2] == limit
    with pytest.raises(UploadError) as error:
        submit("x.csv", limit + b"x")
    assert error.value.status == 413


def test_still_images_and_pdf_must_match():
    image = Image.new("RGB", (4, 4))
    for ext, fmt, mime in (("jpg", "JPEG", "image/jpeg"), ("png", "PNG", "image/png"),
                           ("webp", "WEBP", "image/webp"), ("pdf", "PDF", "application/pdf")):
        stream = BytesIO()
        image.save(stream, format=fmt)
        data = stream.getvalue()
        assert submit("photo." + ext, data)[1] == mime
        with pytest.raises(UploadError):
            submit("photo." + ext, data[:len(data) // 2])
        with pytest.raises(UploadError):
            submit("photo.png" if ext == "jpg" else "photo.jpeg", data)
    with pytest.raises(UploadError):
        submit("bad.pdf", b"%PDF-1.7\nstartxref\n0\n%%EOF")
    animation = BytesIO()
    image.save(animation, format="PNG", save_all=True, append_images=[Image.new("RGB", (4, 4), "red")])
    with pytest.raises(UploadError):
        submit("moving.png", animation.getvalue())


def test_office_packages_require_the_corresponding_document():
    for package, ext, other in ((Workbook(), "xlsx", "docx"), (Document(), "docx", "xlsx")):
        stream = BytesIO()
        package.save(stream)
        assert submit("file." + ext, stream.getvalue())[2] == stream.getvalue()
        with pytest.raises(UploadError):
            submit("file." + other, stream.getvalue())
    bad = BytesIO()
    with ZipFile(bad, "w") as archive:
        archive.writestr("word/document.xml", b"invalid")
    with pytest.raises(UploadError):
        submit("file.docx", bad.getvalue())


def test_upload_paths_are_private_regular_files(tmp_path):
    uid = uuid4().hex
    root = tmp_path / "uploads"
    root.mkdir()
    assert upload_path(tmp_path, uid) == root / uid
    with pytest.raises(UploadError):
        upload_path(tmp_path, "../elsewhere")
    try:
        (root / uid).symlink_to(tmp_path / "other")
    except OSError:
        pytest.skip("Symlinks require additional permissions")
    with pytest.raises(UploadError):
        upload_path(tmp_path, uid)
    root.rename(tmp_path / "old")
    root.symlink_to(tmp_path / "old", target_is_directory=True)
    with pytest.raises(UploadError):
        upload_path(tmp_path, uid)
