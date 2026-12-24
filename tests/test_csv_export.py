import csv
from datetime import date, datetime, timezone
from io import StringIO

import pytest

from core.csv_export import CsvExportError, to_csv


def test_csv_round_trip():
    text = 'Αθήνα, "main"\nsecond line'
    data = to_csv(["Value", "Other"], [
        [text, "001"], [False, None], [-42, 3.5], [date(2026, 2, 1), datetime(2026, 2, 1, 13, 30)],
    ]).read()
    assert data.startswith(b"Value,Other\r\n") and data.endswith(b"\r\n")
    assert list(csv.reader(StringIO(data.decode("utf-8"), newline="")))[1:] == [
        [text, "001"], ["false", ""], ["-42", "3.5"], ["2026-02-01", "2026-02-01T13:30:00"],
    ]


def test_csv_rejects_bad_data_before_delivery():
    for value in ("  +123", "\t@name", "-10", float("inf"), datetime.now(timezone.utc), object()):
        with pytest.raises(CsvExportError):
            to_csv(["A"], [[value]])
    for headers in ([" =1"], [" "], ["A"] * 65):
        with pytest.raises(CsvExportError):
            to_csv(headers, [])
    with pytest.raises(CsvExportError, match="column count"):
        to_csv(["A"], [[1, 2]])
    with pytest.raises(CsvExportError, match="10,000"):
        to_csv(["A"], ([i] for i in range(10_001)))


def test_ordered_fields_only():
    for value in ({"tag", "qty"}, memoryview(b"AB")):
        with pytest.raises(CsvExportError):
            to_csv(value, [])
        with pytest.raises(CsvExportError):
            to_csv(["tag", "qty"], [value])
    with pytest.raises(CsvExportError):
        to_csv(["tag", "qty"], {("Desk", 20)})
    data = to_csv(iter(["tag", "qty"]), (iter(row) for row in [("Desk", 20)]))
    assert data.read() == b"tag,qty\r\nDesk,20\r\n"
