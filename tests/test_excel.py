import math
import sys
from datetime import date
import pytest
from openpyxl import load_workbook
from core.excel import ExcelExportError, to_xlsx, MAX_DATA_ROWS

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


def test_invalid_worksheet_xml():
    with pytest.raises(ExcelExportError):
        to_xlsx(["ID"], [["00123"]], sheet_name="Q1\x01North")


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
    from zipfile import ZipFile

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
