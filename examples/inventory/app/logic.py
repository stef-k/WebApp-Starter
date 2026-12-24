"""Inventory-specific decisions, validation, queries and optimistic edits."""
from __future__ import annotations

import sqlite3
import unicodedata

from core.database import get_database
from core.excel import MAX_DATA_ROWS
from core.pagination import paginate

STATUSES = {"available": "Available", "in_use": "In use", "retired": "Retired"}
SORT_COLUMNS = {"tag": "tag", "name": "name", "location": "location", "status": "status"}

class InvalidRecord(ValueError):
    pass

class MissingRecord(Exception):
    pass

class StaleRecord(Exception):
    pass

def _safe_text(value, key, required, limit):
    value = unicodedata.normalize("NFC", value.strip())
    if (required and not value) or len(value) > limit:
        raise InvalidRecord(f"{key} must contain {'1–' if required else 'at most '}{limit} characters.")
    if any(unicodedata.category(c) in {"Cc", "Cs"} or c in {"\ufffe", "\uffff"} for c in value):
        raise InvalidRecord(f"{key} contains unsupported control characters.")
    return value

def clean_record(raw):
    tag = _safe_text(raw.get("tag", ""), "Inventory tag", True, 64)
    name = _safe_text(raw.get("name", ""), "Name", True, 160)
    location = _safe_text(raw.get("location", ""), "Location", False, 160)
    status = raw.get("status", "")
    if status not in STATUSES:
        raise InvalidRecord("Choose a valid equipment status.")
    return tag, tag.casefold(), name, location, status

def _revision(raw):
    try:
        revision = int(raw)
        if not 0 < revision <= (1 << 63) - 1:
            raise ValueError
        return revision
    except (ValueError, TypeError):
        raise InvalidRecord("Invalid record revision; reopen the record.")

def _item_id(item_id):
    if not 0 < item_id <= (1 << 63) - 1:
        raise MissingRecord

def _fold(value):
    return unicodedata.normalize("NFC", value or "").casefold()

def _query(q, sort, direction):
    query = _fold(q.strip())
    column = SORT_COLUMNS.get(sort, "tag")
    order = "DESC" if direction == "desc" else "ASC"
    # SQL identifiers come only from the fixed whitelist; values are parameters.
    return ("WHERE instr(fold(tag), ?) > 0 OR instr(fold(name), ?) > 0 OR instr(fold(location), ?) > 0 OR instr(fold(replace(status,'_',' ')), ?) > 0",
            (query,) * 4, f"ORDER BY fold({column}) {order}, id ASC")

def _configure(conn):
    conn.create_function("fold", 1, _fold, deterministic=True)

def list_records(q, sort, direction, page, size):
    where, params, order = _query(q, sort, direction)
    with get_database().read() as conn:
        _configure(conn)
        count = conn.execute(f"SELECT COUNT(*) FROM equipment {where}", params).fetchone()[0]
        pagination = paginate(count, page, size)
        rows = conn.execute(f"SELECT * FROM equipment {where} {order} LIMIT ? OFFSET ?",
                            (*params, pagination.limit, pagination.offset)).fetchall()
    return rows, pagination

def export_records(q, sort, direction):
    where, params, order = _query(q, sort, direction)
    with get_database().read() as conn:
        _configure(conn)
        rows = conn.execute(f"SELECT tag,name,location,status FROM equipment {where} {order} LIMIT ?", (*params, MAX_DATA_ROWS + 1)).fetchall()
    if len(rows) > MAX_DATA_ROWS:
        raise InvalidRecord("Narrow the search before exporting more than 10,000 records.")
    return [(row["tag"], row["name"], row["location"], STATUSES[row["status"]]) for row in rows]

def get_record(item_id):
    _item_id(item_id)
    with get_database().read() as conn:
        row = conn.execute("SELECT * FROM equipment WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise MissingRecord
    return row

def create_record(raw):
    values = clean_record(raw)
    try:
        with get_database().write() as conn:
            conn.execute("INSERT INTO equipment(tag,tag_key,name,location,status) VALUES (?,?,?,?,?)", values)
    except sqlite3.IntegrityError as exc:
        raise InvalidRecord("That inventory tag already exists. Choose a unique tag.") from exc

def update_record(item_id, raw):
    _item_id(item_id)
    values = clean_record(raw)
    revision = _revision(raw.get("revision"))
    try:
        with get_database().write() as conn:
            result = conn.execute("UPDATE equipment SET tag=?,tag_key=?,name=?,location=?,status=?,revision=revision+1 WHERE id=? AND revision=?", (*values, item_id, revision))
            if result.rowcount != 1:
                if conn.execute("SELECT id FROM equipment WHERE id=?", (item_id,)).fetchone() is None:
                    raise MissingRecord
                raise StaleRecord
    except sqlite3.IntegrityError as exc:
        raise InvalidRecord("That inventory tag already exists. Choose a unique tag.") from exc

def delete_record(item_id, revision):
    _item_id(item_id)
    revision = _revision(revision)
    with get_database().write() as conn:
        result = conn.execute("DELETE FROM equipment WHERE id=? AND revision=?", (item_id, revision))
        if result.rowcount != 1:
            if conn.execute("SELECT id FROM equipment WHERE id=?", (item_id,)).fetchone() is None:
                raise MissingRecord
            raise StaleRecord

