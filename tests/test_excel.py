from io import BytesIO
from zipfile import ZipFile
import math
import sys
import weakref
from datetime import date
import pytest
from openpyxl import load_workbook
from core.excel import ExcelExportError, to_xlsx, to_xlsx_download, MAX_DATA_ROWS

def test_strings_are_literal_even_if_formula():
    rows = [("00123", "=1+1", "Αθήνα"), ("+123", "-10", "@foo"), (100.25, date(2026,1,1), True)]
    stream = to_xlsx(iter(("Tag", "Name", "Other")), (iter(row) for row in rows), sheet_name="Αθήνα")
    wb = load_workbook(stream)
    try:
        ws = wb.active
        assert ws.title == "Αθήνα"
        for address, expected in {"A2":"00123", "B2":"=1+1", "C2":"Αθήνα", "A3":"+123", "B3":"-10", "C3":"@foo"}.items():
            assert ws[address].value == expected
            assert ws[address].data_type == "s"
        assert ws["A4"].value == 100.25
        assert ws["C4"].value is True
        assert ws.freeze_panes == "A2"
        assert ws.auto_filter.ref == "A1:C4"
    finally:
        wb.close()

@pytest.mark.parametrize("value", ["a\x00b", "x"*32768, 10**16, math.inf, sys.float_info.max, -sys.float_info.max, object()])
def test_refuses_lossy_or_unsafe_values(value):
    with pytest.raises(ExcelExportError):
        to_xlsx(["A"], [[value]])

def test_wrong_shape_and_limit():
    with pytest.raises(ExcelExportError, match="column count"):
        to_xlsx(["A"], [[1,2]])
    with pytest.raises(ExcelExportError, match="10,000"):
        to_xlsx(["A"], ([i] for i in range(MAX_DATA_ROWS + 1)))


def test_reject_ambiguous_fields():
    for value in ({"id": "00123", "name": "Pen"}, "AB", b"AB"):
        with pytest.raises(ExcelExportError):
            to_xlsx(["ID", "Name"], [value])
        with pytest.raises(ExcelExportError):
            to_xlsx(value, [])

    def too_wide():
        yield from ("00123", "extra")
        pytest.fail("Consumed fields beyond the first excess column")

    with pytest.raises(ExcelExportError, match="column count"):
        to_xlsx(["ID"], [too_wide()])


def test_invalid_worksheet_titles():
    for title in ("Q1\x01North", "\ud800", "'26 sales", "Sales '26'", "A" * 30 + "😀"):
        with pytest.raises(ExcelExportError):
            to_xlsx_download(["ID"], [["00123"]], basename="items", sheet_name=title)


def test_worksheet_title_respects_case():
    workbook = load_workbook(to_xlsx(["Name"], [], sheet_name="sheet"))
    try:
        assert workbook.sheetnames == ["sheet"]
    finally:
        workbook.close()


def test_calendar_boundaries():
    from datetime import datetime
    values = [date(1900, 3, 1), datetime(2026, 12, 31, 23, 59, 59, 999999), datetime.max]
    wb = load_workbook(to_xlsx(["Date"], [[value] for value in values]))
    try:
        assert [row[0].value for row in list(wb.active.rows)[1:]] == [
            datetime(1900, 3, 1), datetime(2026, 12, 31, 23, 59, 59, 999000),
            datetime(9999, 12, 31, 23, 59, 59, 999000)]
    finally:
        wb.close()
    with pytest.raises(ExcelExportError, match="ISO"):
        to_xlsx(["Date"], [[date(1899, 12, 31)]])


def test_literal_office_escapes_remain_distinct():
    from xml.etree import ElementTree

    tags = ["A", "_x0041_", "Part A", "Part_x0020_A", "Desk_01"]
    stream = to_xlsx(["Tag"], [[tag] for tag in tags])
    wb = load_workbook(stream)
    try:
        assert [cell.value for cell in wb.active["A"]] == ["Tag", *tags]
    finally:
        wb.close()
    # Calc decodes escapes within each text run, unlike openpyxl.
    with ZipFile(stream) as archive:
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        for run in sheet.iterfind(".//{*}t"):
            assert "_x0041_" not in run.text and "_x0020_" not in run.text


SHEET_TITLE = "Αθήνα '26 - Monthly turnover 😀"  # Exactly 31 UTF-16 code units.


def _read_part(stream):
    wb = load_workbook(stream, read_only=True)
    try:
        assert wb.sheetnames == [SHEET_TITLE]
        rows = wb.active.values
        assert next(rows) == ("Tag",)
        return [tag for tag, in rows]
    finally:
        wb.close()


@pytest.mark.parametrize("count", [0, 10000, 10001, 20000])
def test_excel_download_boundaries(count):
    tags = ["=literal" if i in (9999, 10000) else f"{i:06d}" for i in range(count)]
    rows = ((tag,) for tag in tags)
    stream, name, mime = to_xlsx_download(iter(["Tag"]), rows, basename="items", sheet_name=SHEET_TITLE, row_count=count)
    with stream:
        assert stream.tell() == 0
        if count <= MAX_DATA_ROWS:
            assert name == "items.xlsx"
            assert mime == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            assert _read_part(stream) == tags
        else:
            assert (name, mime) == ("items-excel.zip", "application/zip")
            with ZipFile(stream) as archive:
                assert archive.namelist() == ["items-001.xlsx", "items-002.xlsx"]
                assert _read_part(BytesIO(archive.read("items-001.xlsx"))) == tags[:10000]
                assert _read_part(BytesIO(archive.read("items-002.xlsx"))) == tags[10000:]


def test_blank_final_part_keeps_every_record(monkeypatch):
    monkeypatch.setattr("core.excel.MAX_DATA_ROWS", 2)
    rows = [("Athens", 0), (" ", False), ("", None), (None, None)]
    stream, _, _ = to_xlsx_download(["Branch", "Fees"], rows, basename="fees")
    with stream, ZipFile(stream) as archive:
        # Read-only mode trusts sheet dimensions even when no cells were saved.
        wb = load_workbook(BytesIO(archive.read("fees-002.xlsx")))
        try:
            assert list(wb.active.values) == [("Branch", "Fees"), (None, None), (None, None)]
        finally:
            wb.close()


def test_streaming_large_worksheet(monkeypatch):
    monkeypatch.setattr("zipfile.ZIP64_LIMIT", 50_000)
    tags = [str(i) * 15_000 for i in range(10)]
    with to_xlsx(["Tag"], ((tag,) for tag in tags), sheet_name=SHEET_TITLE) as stream:
        assert _read_part(stream) == tags


def test_excel_download_checks_names_and_counts():
    for name in ("", "a.zip", "../part", "a" * 81, "CoM1", "lpt9", "NUL", None):
        rows = iter([(1,)])
        with pytest.raises(ExcelExportError):
            to_xlsx_download(["ID"], rows, basename=name, row_count=1)
        assert next(rows) == (1,)
    for count in (None, -1, True, 1.0, 2):
        with pytest.raises(ExcelExportError):
            to_xlsx_download(["ID"], iter([(1,)]), basename="ids", row_count=count)
    rows = iter([(1,), (2,), (3,)])
    with pytest.raises(ExcelExportError):
        to_xlsx_download(["ID"], rows, basename="ids", row_count=1)
    assert next(rows) == (3,)


def test_excel_download_releases_previous_part_before_reading_next(monkeypatch):
    monkeypatch.setattr("core.excel.MAX_DATA_ROWS", 2)

    class TrackedDate(date):
        pass

    def rows():
        value = TrackedDate(2026, 1, 1)
        reference = weakref.ref(value)
        yield (value,)
        del value
        yield (None,)
        assert reference() is None
        yield (None,)

    stream, _, _ = to_xlsx_download(["Date"], rows(), basename="dates", row_count=3)
    stream.close()


def test_excel_download_aborts_failed_archive(monkeypatch):
    monkeypatch.setattr("core.excel.MAX_DATA_ROWS", 1)
    with pytest.raises(ExcelExportError, match="Unsupported"):
        to_xlsx_download(["ID"], [(1,), (object(),)], basename="ids")

    class FailedArchive(ZipFile):
        def writestr(self, name, data):
            nonlocal output
            output = self.fp
            raise OSError("archive failed")

    output = None
    monkeypatch.setattr("core.excel.ZipFile", FailedArchive)
    with pytest.raises(OSError, match="archive failed"):
        to_xlsx_download(["ID"], [(1,), (2,)], basename="ids")
    assert output.closed


@pytest.mark.parametrize("split", [False, True])
def test_worksheet_failure_leaves_no_scratch_file(tmp_path, monkeypatch, split):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr("core.excel.MAX_DATA_ROWS", 1)
    open_member = ZipFile.open
    failure = OSError("worksheet write failed")
    sheets = 0

    def fail(data):
        raise failure

    def fail_during_sheet(archive, name, mode="r", **kwargs):
        nonlocal sheets
        member = open_member(archive, name, mode, **kwargs)
        filename = name if isinstance(name, str) else name.filename
        if mode == "w" and filename.startswith("xl/worksheets/"):
            sheets += 1
            if sheets == (2 if split else 1):
                member.write = fail
        return member

    monkeypatch.setattr(ZipFile, "open", fail_during_sheet)
    row = ("private" * 3000,)
    with pytest.raises(OSError) as exc:
        if split:
            to_xlsx_download(["ID"], [("first",), row], basename="ids")
        else:
            to_xlsx(["ID"], [row])
    assert exc.value is failure
    assert not list(tmp_path.iterdir())
