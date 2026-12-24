"""Safe, small-office XLSX export. Callers explicitly choose columns and rows."""
from __future__ import annotations

import math
import re
from collections.abc import Mapping, Set
from itertools import islice
from datetime import date, datetime
from io import BytesIO

MAX_DATA_ROWS = 10000
MAX_COLUMNS = 64
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")

class ExcelExportError(ValueError):
    """The data cannot be represented without loss or exceeds the supported size."""

def _cell_value(cell, value):
    if isinstance(value, str):
        if len(value.encode("utf-16-le", errors="surrogatepass")) // 2 > 32767 or _INVALID_XML.search(value):
            raise ExcelExportError("A text cell contains characters or a length unsupported by Excel")
        cell.value = value
        # Treat *all* supplied strings literally, including formulas and
        # leading-zero identifiers; never evaluate user-supplied expressions.
        cell.data_type = "s"
    elif value is None or isinstance(value, bool):
        cell.value = value
    elif isinstance(value, int):
        if abs(value) >= 10**15:
            raise ExcelExportError("Large integer would lose Excel precision; pass it as text")
        cell.value = value
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ExcelExportError("A numeric cell is not finite")
        cell.value = value
    elif isinstance(value, (date, datetime)):
        if isinstance(value, datetime) and value.tzinfo is not None:
            raise ExcelExportError("Time-zone-aware datetime must be converted to explicit text")
        cell.value = value
    else:
        raise ExcelExportError("Unsupported Excel cell value type")

def _items(values):
    # A mapping iterates its keys, and a string iterates its characters.
    if isinstance(values, (str, bytes, bytearray, memoryview, Mapping, Set)):
        raise ExcelExportError("Supply ordered headers and rows of fields")
    try:
        return iter(values)
    except TypeError as exc:
        raise ExcelExportError("Supply iterable headers and rows") from exc


def to_xlsx(headers, rows, *, sheet_name="Records") -> BytesIO:
    """Return a seekable workbook with literal text and bounded data size."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    names = tuple(islice(_items(headers), MAX_COLUMNS + 1))
    if not 1 <= len(names) <= MAX_COLUMNS or not all(isinstance(s, str) and s.strip() for s in names):
        raise ExcelExportError("Supply 1–64 nonempty column labels")
    if (not isinstance(sheet_name, str) or not sheet_name or len(sheet_name) > 31
            or _INVALID_XML.search(sheet_name) or re.search(r'[\\/:?*\[\]]', sheet_name)):
        raise ExcelExportError("Invalid worksheet title")
    wb = Workbook()
    try:
        ws = wb.active
        ws.title = sheet_name
        for n, header in enumerate(names, 1):
            cell = ws.cell(1, n)
            _cell_value(cell, header)
            cell.font = Font(bold=True)
        for index, row in enumerate(_items(rows), 1):
            if index > MAX_DATA_ROWS:
                raise ExcelExportError("Export exceeds 10,000 data rows; narrow the selection")
            values = tuple(islice(_items(row), len(names) + 1))
            if len(values) != len(names):
                raise ExcelExportError("Each row must match the column count")
            for column, value in enumerate(values, 1):
                _cell_value(ws.cell(index + 1, column), value)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        stream = BytesIO()
        wb.save(stream)
        stream.seek(0)
        return stream
    finally:
        wb.close()

