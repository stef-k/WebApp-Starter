import math
from datetime import date
import pytest
from openpyxl import load_workbook
from core.excel import ExcelExportError, to_xlsx, MAX_DATA_ROWS

def test_strings_are_literal_even_if_formula():
    stream = to_xlsx(("Tag", "Name", "Other"), [("00123", "=1+1", 'Αθήνα'), ("+123", "-10", "@foo"), ("", date(2026,1,1), True)])
    wb = load_workbook(stream)
    try:
        ws = wb.active
        for address, expected in {"A2":"00123", "B2":"=1+1", "C2":"Αθήνα", "A3":"+123", "B3":"-10", "C3":"@foo"}.items():
            assert ws[address].value == expected
            assert ws[address].data_type == "s"
        assert ws["C4"].value is True
        assert ws.freeze_panes == "A2"
        assert ws.auto_filter.ref == "A1:C4"
    finally:
        wb.close()

@pytest.mark.parametrize("value", ["a\x00b", "x"*32768, 10**16, math.inf, object()])
def test_refuses_lossy_or_unsafe_values(value):
    with pytest.raises(ExcelExportError):
        to_xlsx(["A"], [[value]])

def test_wrong_shape_and_limit():
    with pytest.raises(ExcelExportError, match="column count"):
        to_xlsx(["A"], [[1,2]])
    with pytest.raises(ExcelExportError, match="10,000"):
        to_xlsx(["A"], ([i] for i in range(MAX_DATA_ROWS + 1)))

