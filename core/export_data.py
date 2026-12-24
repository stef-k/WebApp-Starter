"""Shared constraints for tabular data and Office XML text."""
import re

MAX_DATA_ROWS = 10000
MAX_COLUMNS = 64
INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
