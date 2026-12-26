"""Small application utilities that need no optional starter features."""
from datetime import date, datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
from uuid import uuid4

from flask import Response, current_app, send_file

from .locales import format_message


def starter_text(key: str, /, **values) -> str:
    """Format a built-in message for this Flask app. Templates escape the plain result."""
    return format_message(current_app.extensions["starter_messages"], key, values)


def generate_id() -> str:
    """Return a random UUID4 as 32 lowercase hexadecimal characters."""
    return uuid4().hex


def record_snapshot(values: tuple | list) -> str:
    """Hash a key and raw fields in fixed order for comparison, never authorization."""
    if (type(values) is not tuple and type(values) is not list) or not values:
        raise ValueError("Expected a nonempty plain tuple or list")
    for value in values:
        if value is None or (type(value) is int and -(2**63) <= value < 2**63):
            continue
        if type(value) is str and not re.search(r"[\ud800-\udfff]", value):
            continue
        raise ValueError("Expected signed 64-bit integers, Unicode text without surrogates or None")
    data = json.dumps(values, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return sha256(data).hexdigest()


def get_logger():
    """Get this application's diagnostics writer within a Flask app context."""
    return current_app.extensions["starter_diagnostics"]


def get_settings() -> dict:
    """Return the active app's effective settings. Treat this shared mapping as read-only."""
    return current_app.config["STARTER_SETTINGS"]


def get_data_dir() -> Path:
    """Return the active app's persistent data directory without creating files."""
    return current_app.config["STARTER_DATA_DIR"]


def download_file(content: bytes | BytesIO, filename: str, mimetype: str | None = None) -> Response:
    """Send generated content from the beginning. Flask closes the stream after delivery."""
    if isinstance(content, bytes):
        content = BytesIO(content)
    if not isinstance(content, BytesIO):
        raise TypeError("Expected bytes or BytesIO")
    if not filename or filename in (".", "..") or any(c in "/\\:" or not c.isprintable() for c in filename):
        raise ValueError("Supply a plain download filename")
    content.seek(0)
    return send_file(content, as_attachment=True, download_name=filename, mimetype=mimetype)


def normalize_text(text: str) -> str:
    """Normalize a single-line label to NFC with one space between words."""
    return unicodedata.normalize("NFC", " ".join(text.split()))


def format_file_size(size: int) -> str:
    """Display a byte count in binary units with at most one decimal place."""
    if type(size) is not int or size < 0:
        raise ValueError("Expected a nonnegative integer byte count")
    if size < 1024:
        return f"{size} B"
    value = size
    for unit in ("KiB", "MiB", "GiB", "TiB", "PiB", "EiB"):
        value /= 1024
        if round(value, 1) < 1024:
            break
    return f"{value:.1f}".removesuffix(".0") + f" {unit}"


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def format_date(value: date, pattern: str = "%Y-%m-%d") -> str:
    """Format a date or datetime with strftime, preserving its timezone."""
    return value.strftime(pattern)
