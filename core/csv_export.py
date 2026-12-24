"""Bounded CSV interchange for app-selected columns and authorized rows."""
import csv
import math
from datetime import date, datetime
from io import BytesIO, StringIO
from itertools import islice

from .export_data import MAX_COLUMNS, MAX_DATA_ROWS, ordered_items


class CsvExportError(ValueError):
    """The supplied table cannot be exported as CSV."""


def _cell(value):
    if isinstance(value, str):
        if value.lstrip().startswith(("=", "+", "-", "@")):
            raise CsvExportError("CSV cannot export formula-like text. Use XLSX to keep it literal.")
        return value
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int) or isinstance(value, float) and math.isfinite(value):
        return str(value)
    if isinstance(value, date):
        if isinstance(value, datetime) and value.tzinfo is not None:
            raise CsvExportError("Convert timezone-aware datetimes to explicit text before CSV export.")
        return value.isoformat()
    raise CsvExportError("Unsupported CSV value. Supply text, finite numbers, booleans, dates or None.")


def to_csv(headers, rows) -> BytesIO:
    """Return a rewound UTF-8 CSV stream, or raise CsvExportError before delivery."""
    names = tuple(islice(ordered_items(headers, CsvExportError), MAX_COLUMNS + 1))
    if not 1 <= len(names) <= MAX_COLUMNS or not all(isinstance(s, str) and s.strip() for s in names):
        raise CsvExportError("Supply 1–64 nonempty column labels.")
    output = StringIO(newline="")
    writer = csv.writer(output)
    try:
        writer.writerow(_cell(name) for name in names)
        for index, row in enumerate(ordered_items(rows, CsvExportError), 1):
            if index > MAX_DATA_ROWS:
                raise CsvExportError("Export exceeds 10,000 data rows. Narrow the selection.")
            fields = tuple(islice(ordered_items(row, CsvExportError), len(names) + 1))
            if len(fields) != len(names):
                raise CsvExportError("Each row must match the column count.")
            writer.writerow(_cell(value) for value in fields)
        return BytesIO(output.getvalue().encode("utf-8"))
    except CsvExportError:
        raise
    except (ValueError, csv.Error) as exc:
        raise CsvExportError("A value cannot be represented in UTF-8 CSV.") from exc
