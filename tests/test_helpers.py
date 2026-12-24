from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID

import pytest
from flask import Flask

from core.helpers import download_file, format_date, format_file_size, generate_id, normalize_text, utc_now


def test_identifiers_and_display_values():
    key = generate_id()
    assert UUID(key).version == 4 and UUID(key).hex == key and key != generate_id()
    assert normalize_text("  Cafe\u0301\t  ABC\n") == "Café ABC"
    assert format_file_size(0) == "0 B"
    assert format_file_size(1024) == "1 KiB"
    assert format_file_size(1536 * 1024) == "1.5 MiB"
    with pytest.raises(ValueError):
        format_file_size(-1)
    now = utc_now()
    assert now.tzinfo is timezone.utc
    assert format_date(now) == now.date().isoformat()
    assert format_date(datetime(2026, 12, 24), "%d/%m/%Y") == "24/12/2026"


def test_download_generated_content():
    with Flask(__name__).test_request_context():
        stream = BytesIO()
        stream.write(b"hello")
        for content in (stream, b"hello"):
            response = download_file(content, "note.txt")
            assert response.headers["Content-Disposition"] == "attachment; filename=note.txt"
            assert b"".join(response.response) == b"hello"
            response.close()
        with pytest.raises(TypeError):
            download_file("note.txt", "note.txt")
