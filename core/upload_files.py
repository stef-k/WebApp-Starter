"""Private upload paths and format checks shared by local attachment helpers."""
from io import BytesIO
from pathlib import Path
import re
import stat
from xml.etree import ElementTree
from zipfile import ZipFile


_TYPES = {
    "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
    "csv": "text/csv", "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class UploadError(ValueError):
    """Public upload rejection with a safe message and suggested HTTP status."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def upload_path(data_dir: Path, upload_id: str) -> Path:
    """Resolve a generated flat name. Never use a client filename for storage."""
    root = data_dir / "uploads"
    try:
        if not isinstance(upload_id, str) or not re.fullmatch("[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}", upload_id):
            raise ValueError
        path = root / upload_id
        if root.is_symlink() or root.is_junction() or not root.is_dir():
            raise ValueError
        try:
            info = path.lstat()
        except FileNotFoundError:
            return path
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError
        return path
    except (OSError, ValueError) as exc:
        raise UploadError("Upload storage is unavailable.", 500) from exc


def _check_image(data, mime):
    from PIL import Image

    fmt = mime.split("/")[1].upper()
    with Image.open(BytesIO(data), formats=[fmt]) as image:
        if image.width * image.height > 25_000_000 or getattr(image, "n_frames", 1) != 1:
            raise UploadError("Use a single still image up to 25 million pixels.")
        image.load()


def _check_office(data, ext):
    part, root = ("word/document.xml", "document") if ext == "docx" else ("xl/workbook.xml", "workbook")
    with ZipFile(BytesIO(data)) as archive:
        # Only inspect the package manifest, relationships and main part.
        for name in ("[Content_Types].xml", "_rels/.rels", part):
            if archive.getinfo(name).file_size > (64 if name == part else 1) * 1024 * 1024:
                raise UploadError("The Office document structure is too large.")
        types = ElementTree.fromstring(archive.read("[Content_Types].xml"))
        links = ElementTree.fromstring(archive.read("_rels/.rels"))
        if not any(item.get("PartName") == "/" + part and item.get("ContentType") == _TYPES[ext] + ".main+xml"
                   for item in types.findall("{*}Override")):
            raise ValueError
        if not any(rel.get("Target", "").lstrip("/") == part and rel.get("Type", "").endswith("/officeDocument")
                   for rel in links.findall("{*}Relationship")):
            raise ValueError
        with archive.open(part) as stream:
            parser = ElementTree.iterparse(stream)
            for _, element in parser:
                element.clear()
            if parser.root.tag.rpartition("}")[2] != root:
                raise ValueError


def _check_content(data, ext):
    if not data:
        raise ValueError
    if ext == "csv":
        text = data.decode("utf-8-sig")
        if not text.strip() or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text):
            raise ValueError
    elif ext == "pdf":
        end = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*\Z", data[-1024:])
        if not re.match(rb"%PDF-\d\.\d[\r\n]", data) or not end:
            raise ValueError
        # The final offset points to an xref table or a cross-reference stream object.
        offset = int(end[1])
        if not re.match(rb"(?:xref|\d+\s+\d+\s+obj)\b", data[offset:offset + 64]):
            raise ValueError
    elif ext in ("docx", "xlsx"):
        _check_office(data, ext)
    else:
        _check_image(data, _TYPES[ext])


def validate_upload(file, *, max_file_size_mb: int) -> tuple[str, str, bytes]:
    """Enforce the configured MiB limit on actual bytes and ignore client type and size hints."""
    name = getattr(file, "filename", None)
    if not isinstance(name, str) or re.search(r"[/\\:\x00-\x1f\x7f-\x9f\ud800-\udfff]", name):
        raise UploadError("Choose a plain filename without paths or control characters.")
    stem, _, suffix = name.rpartition(".")
    ext = suffix.lower()
    if not stem.strip(" .") or ext not in _TYPES:
        raise UploadError("Choose a JPEG, PNG, WebP, PDF, DOCX, XLSX or CSV file.")
    max_bytes = max_file_size_mb * 1024 * 1024
    try:
        data = file.stream.read(max_bytes + 1)
    except (OSError, ValueError) as exc:
        raise UploadError("Could not read the submitted file.", 500) from exc
    if len(data) > max_bytes:
        raise UploadError(f"Choose a file up to {max_file_size_mb} MiB.", 413)
    try:
        _check_content(data, ext)
    except UploadError:
        raise
    except Exception as exc:
        # Image, XML and ZIP decoders expose different exceptions for malformed input.
        raise UploadError("Check the file contents and extension.") from exc
    return name, _TYPES[ext], data
