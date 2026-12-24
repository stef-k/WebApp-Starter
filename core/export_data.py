"""Shared constraints for tabular data and Office XML text."""
from collections.abc import Mapping, Set
import re

MAX_DATA_ROWS = 10000
MAX_COLUMNS = 64
INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def ordered_items(values, error: type[ValueError]):
    """Reject collections that silently turn keys, characters or bytes into fields."""
    if isinstance(values, (str, bytes, bytearray, memoryview, Mapping, Set)):
        raise error("Supply ordered headers and rows of fields")
    try:
        return iter(values)
    except TypeError as exc:
        raise error("Supply iterable headers and rows") from exc
