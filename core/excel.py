"""Safe, small-office XLSX export. Callers explicitly choose columns and rows."""
from __future__ import annotations

import math
import re
from itertools import islice
from datetime import date, datetime
from io import BytesIO

from .export_data import INVALID_XML, MAX_COLUMNS, MAX_DATA_ROWS, ordered_items


# Split after the underscore so Office readers cannot decode a literal _xHHHH_.
_ESCAPE_BOUNDARY = re.compile(r"(?<=_)(?=x[0-9a-fA-F]{4}_)")


class ExcelExportError(ValueError):
    """The data cannot be represented without loss or exceeds the supported size."""

def _cell_value(cell, value):
    if isinstance(value, str):
        if len(value.encode("utf-16-le", errors="surrogatepass")) // 2 > 32767 or INVALID_XML.search(value):
            raise ExcelExportError("A text cell contains characters or a length unsupported by Excel")
        if _ESCAPE_BOUNDARY.search(value):
            from openpyxl.cell.rich_text import CellRichText
            cell.value = CellRichText(_ESCAPE_BOUNDARY.split(value))
        else:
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
        # openpyxl writes 16 significant digits. Rounding can overflow a finite float.
        if not math.isfinite(float(format(value, ".16g"))):
            raise ExcelExportError("Number outside the finite spreadsheet range. Pass it as text.")
        cell.value = value
    elif isinstance(value, (date, datetime)):
        # Spreadsheet readers disagree on serial dates before Excel's fictitious leap day.
        if value.toordinal() < date(1900, 3, 1).toordinal():
            raise ExcelExportError("For dates before 1900-03-01 pass ISO text")
        if isinstance(value, datetime):
            if value.tzinfo is not None:
                raise ExcelExportError("Time-zone-aware datetime must be converted to ISO text")
            # Rounding a late timestamp can advance the day or overflow year 9999.
            value = value.replace(microsecond=value.microsecond // 1000 * 1000)
        cell.value = value
    else:
        raise ExcelExportError("Unsupported Excel cell value type")

def to_xlsx(headers, rows, *, sheet_name="Records") -> BytesIO:
    """Return a seekable workbook with literal text and bounded data size."""
    from openpyxl import Workbook
    from openpyxl.styles import Font

    names = tuple(islice(ordered_items(headers, ExcelExportError), MAX_COLUMNS + 1))
    if not 1 <= len(names) <= MAX_COLUMNS or not all(isinstance(s, str) and s.strip() for s in names):
        raise ExcelExportError("Supply 1–64 nonempty column labels")
    if (not isinstance(sheet_name, str) or not sheet_name or len(sheet_name) > 31
            or INVALID_XML.search(sheet_name) or re.search(r'[\\/:?*\[\]]', sheet_name)):
        raise ExcelExportError("Invalid worksheet title")
    wb = Workbook()
    try:
        # Renaming the default Sheet to "sheet" makes openpyxl append a suffix.
        wb.remove(wb.active)
        ws = wb.create_sheet(title=sheet_name)
        for n, header in enumerate(names, 1):
            cell = ws.cell(1, n)
            _cell_value(cell, header)
            cell.font = Font(bold=True)
        for index, row in enumerate(ordered_items(rows, ExcelExportError), 1):
            if index > MAX_DATA_ROWS:
                raise ExcelExportError("Export exceeds 10,000 data rows; narrow the selection")
            values = tuple(islice(ordered_items(row, ExcelExportError), len(names) + 1))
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

