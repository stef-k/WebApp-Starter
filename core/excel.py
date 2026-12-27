"""Safe, small-office XLSX export. Callers explicitly choose columns and rows."""
from __future__ import annotations

import math
import re
from collections.abc import Sized
from contextlib import contextmanager, suppress
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from itertools import islice
from zipfile import ZIP_DEFLATED, ZipFile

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


def _headers(headers):
    names = tuple(islice(ordered_items(headers, ExcelExportError), MAX_COLUMNS + 1))
    if not 1 <= len(names) <= MAX_COLUMNS or not all(isinstance(s, str) and s.strip() for s in names):
        raise ExcelExportError("Supply 1–64 nonempty column labels")
    return names


@contextmanager
def _close_after_write(resource):
    """XML and ZIP writers can fail again while finalizing a failed write."""
    try:
        yield resource
    except BaseException:
        with suppress(Exception):
            resource.close()
        raise
    else:
        resource.close()


def _save_workbook(workbook, stream):
    """Stream plain tables directly into XLSX, without openpyxl's temporary XML."""
    from openpyxl.worksheet._writer import WorksheetWriter
    from openpyxl.writer.excel import ExcelWriter

    # Pinned openpyxl 3.1.5. Recheck the writer hook, relationships and
    # manifest on upgrade. Our sheets contain cells and formatting only.
    class TableWriter(ExcelWriter):
        def write_worksheet(self, ws):
            # The XML size is unknown until the last row, and can exceed 2 GiB.
            with _close_after_write(self._archive.open(ws.path[1:], "w", force_zip64=True)) as entry:
                with _close_after_write(WorksheetWriter(ws, out=entry)) as writer:
                    writer.write()
            ws._rels = writer._rels
            self.manifest.append(ws)

    workbook.properties.modified = datetime.now(UTC).replace(tzinfo=None)
    with _close_after_write(ZipFile(stream, "w", ZIP_DEFLATED)) as archive:
        TableWriter(workbook, archive).write_data()


def to_xlsx(headers, rows, *, sheet_name="Records") -> BytesIO:
    """Return a seekable workbook with literal text and bounded data size."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    names = _headers(headers)
    if (not isinstance(sheet_name, str) or not sheet_name or len(sheet_name) > 31
            or sheet_name.startswith("'") or sheet_name.endswith("'")
            or INVALID_XML.search(sheet_name) or re.search(r'[\\/:?*\[\]]', sheet_name)
            or len(sheet_name.encode("utf-16-le")) // 2 > 31):
        raise ExcelExportError("Invalid worksheet title")
    wb = Workbook()
    try:
        # Renaming the default Sheet to "sheet" makes openpyxl append a suffix.
        wb.remove(wb.active)
        ws = wb.create_sheet(title=sheet_name)
        blank_alignment = Alignment(vertical="bottom")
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
            if all(value is None or value == "" for value in values):
                # Readers can drop trailing blank rows unless one cell has a style.
                ws.cell(index + 1, 1).alignment = blank_alignment
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        stream = BytesIO()
        try:
            _save_workbook(wb, stream)
            stream.seek(0)
            return stream
        except BaseException:
            stream.close()
            raise
    finally:
        # openpyxl 3.1.5 leaves normal worksheets and cells in a cycle on
        # close. Clear in place even on failure. delete_rows sorts all cell
        # keys and allocates another full index while memory may be tight.
        for sheet in wb.worksheets:
            sheet._cells.clear()
        wb.close()


def _part_rows(source, size, *, final):
    """Stop at a part boundary without reading ahead into the next part."""
    end = object()
    for _ in range(size):
        row = next(source, end)
        if row is end:
            raise ExcelExportError("Fewer rows than the supplied count")
        yield row
    if final and next(source, end) is not end:
        raise ExcelExportError("More rows than the supplied count")


def to_xlsx_download(headers, rows, *, basename, sheet_name="Records", row_count=None) -> tuple[BytesIO, str, str]:
    """Build a workbook or a ZIP of numbered workbooks for download_file.

    Supply a finite ordered snapshot and its exact row_count if it has no len().
    The caller owns the returned stream. The entire result stays in memory.
    """
    if (not isinstance(basename, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", basename)
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", basename.upper())):
        raise ExcelExportError("Supply a plain, non-reserved download basename without extension")
    if row_count is None and isinstance(rows, Sized):
        row_count = len(rows)
    if type(row_count) is not int or row_count < 0:
        raise ExcelExportError("Supply a nonnegative integer row_count for the export")
    names = _headers(headers)
    source = ordered_items(rows, ExcelExportError)
    if row_count <= MAX_DATA_ROWS:
        stream = to_xlsx(names, _part_rows(source, row_count, final=True), sheet_name=sheet_name)
        return stream, f"{basename}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    parts = (row_count + MAX_DATA_ROWS - 1) // MAX_DATA_ROWS
    # Count digits without converting an unverified, possibly huge count to text.
    width = max(3, Decimal(parts).adjusted() + 1)
    stream = BytesIO()
    try:
        with _close_after_write(ZipFile(stream, "w")) as archive:
            for number in range(1, parts + 1):
                size = min(MAX_DATA_ROWS, row_count - (number - 1) * MAX_DATA_ROWS)
                batch = _part_rows(source, size, final=number == parts)
                with to_xlsx(names, batch, sheet_name=sheet_name) as workbook:
                    archive.writestr(f"{basename}-{number:0{width}d}.xlsx", workbook.getvalue())
        stream.seek(0)
        return stream, f"{basename}-excel.zip", "application/zip"
    except BaseException:
        stream.close()
        raise
