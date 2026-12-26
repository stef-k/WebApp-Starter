from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID

import pytest
from flask import Flask

from core.helpers import download_file, format_date, format_file_size, generate_id, normalize_text, record_snapshot, utc_now


def test_record_snapshot_preserves_raw_storage_values():
    expected = "acc27a99a494e5505962d8d002e499b1a533b9aa433ddf842ea08c4f9a568b9d"
    assert record_snapshot([7, "A", None]) == record_snapshot((7, "A", None)) == expected
    fields = [None, "", 7, "7", " Å", "Å", "A\u030a", "\n", "\r\n", -(2**63), 2**63 - 1]
    assert len({record_snapshot((-7, value)) for value in fields}) == len(fields)
    assert record_snapshot((None, "A", 7)) != expected


def test_record_snapshot_rejects_unsupported_values_without_echoing_them():
    class Label(str):
        pass

    for values in ([], (), "private", {"private": 1}, [Label("private")], [True], [2**63],
                   [-(2**63) - 1], [1.0], [b"private"], [["private"]], ["private\ud800"]):
        with pytest.raises(ValueError) as error:
            record_snapshot(values)
        assert "private" not in str(error.value)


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
