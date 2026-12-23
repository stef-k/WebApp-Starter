# Record committed inventory changes

In a disposable starter checkout, replace the entire root `app/` directory
with a copy of [the inventory app](../examples/inventory/app/). Use a fresh
data directory. The following edits belong only to that copy. Rebuild your
own package with the normal build script to ship them.

## Add an application migration

Save this as `app/migrations/0002_audit.sql`. Startup applies it after
`0001_inventory.sql`. Existing items gain history from the next change onward.

```sql
CREATE TABLE equipment_events (
    event_id INTEGER PRIMARY KEY,
    occurred_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    action TEXT NOT NULL CHECK(action IN ('create','edit','delete')),
    equipment_id INTEGER NOT NULL,
    actor_id INTEGER,
    actor_name TEXT NOT NULL
);
```

Keep IDs independent of foreign keys. Equipment can be deleted and named
accounts live in a separate database. A named account keeps its ID and
username as seen at the time of the request. The pair `NULL` and
`shared Admin` identifies the shared password, which cannot identify a person.

## Pass the authenticated actor

In `app/routes.py`, replace the security import and each corresponding call
in its existing POST handler. Keep all decorators and error handling.
Only read identity after the role guard succeeds. Ignore any actor fields in forms.

```python
from core.security import current_account, roles_required

# add()
logic.create_record(request.form, current_account())
# edit()
logic.update_record(item_id, request.form, current_account())
# delete()
logic.delete_record(item_id, request.form.get("revision"), current_account())
```

## Write both rows together

In `app/logic.py`, replace everything from `def create_record` through the end
of the file. Only the equipment statement translates a unique tag violation.
Let event errors escape the write block so it rolls back both changes.

```python
def _event(conn, action, item_id, actor):
    # Use the caller's open transaction. Store no form data or credentials.
    actor_id = actor.get("id")
    name = actor["username"] if actor_id is not None else "shared Admin"
    conn.execute(
        "INSERT INTO equipment_events(action,equipment_id,actor_id,actor_name) "
        "VALUES (?,?,?,?)", (action, item_id, actor_id, name)
    )

def _write_equipment(conn, sql, params):
    try:
        return conn.execute(sql, params)
    except sqlite3.IntegrityError as exc:
        # tag_key is the only UNIQUE constraint on equipment.
        if exc.sqlite_errorcode != sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise
        raise InvalidRecord("That inventory tag already exists. Choose a unique tag.") from exc

def _check_change(conn, result, item_id):
    if result.rowcount != 1:
        if conn.execute("SELECT id FROM equipment WHERE id=?", (item_id,)).fetchone() is None:
            raise MissingRecord
        raise StaleRecord

def create_record(raw, actor):
    values = clean_record(raw)
    with get_database().write() as conn:
        result = _write_equipment(conn,
            "INSERT INTO equipment(tag,tag_key,name,location,status) VALUES (?,?,?,?,?)",
            values)
        _event(conn, "create", result.lastrowid, actor)

def update_record(item_id, raw, actor):
    _item_id(item_id)
    values = clean_record(raw)
    revision = _revision(raw.get("revision"))
    with get_database().write() as conn:
        result = _write_equipment(conn,
            "UPDATE equipment SET tag=?,tag_key=?,name=?,location=?,status=?,"
            "revision=revision+1 WHERE id=? AND revision=?", (*values, item_id, revision))
        _check_change(conn, result, item_id)
        _event(conn, "edit", item_id, actor)

def delete_record(item_id, revision, actor):
    _item_id(item_id)
    revision = _revision(revision)
    with get_database().write() as conn:
        result = conn.execute("DELETE FROM equipment WHERE id=? AND revision=?",
                              (item_id, revision))
        _check_change(conn, result, item_id)
        _event(conn, "delete", item_id, actor)
```

## Check the copy

1. Enable [named accounts](../examples/inventory/README.md#select-the-access-mode).
   Create an editor and sign in as that user. Add an item and open its edit
   form twice. Save one edit, then submit the stale tab. Expect a conflict.
2. As an administrator, inspect `SELECT * FROM equipment_events ORDER BY event_id`
   in the disposable `inventory.sqlite`. Expect one create and one edit with
   the same equipment ID and the editor's ID and username.
3. To simulate an event failure, run the following SQL in that disposable
   database. Try a fresh edit. Expect a server error, no duplicate tag
   message and unchanged item, revision and event count. Remove the trigger
   with `DROP TRIGGER reject_event;` before continuing.

```sql
CREATE TRIGGER reject_event BEFORE INSERT ON equipment_events
BEGIN
    SELECT RAISE(ABORT, 'event refused');
END;
```

## Protect the history

Restrict database and backup access to the service and trusted administrators.
Keep events out of ordinary views and exports. Guard any future history view
with `@roles_required("admin")`. [Business backups](backups.md) include these
rows. Set a retention period for usernames and events, prune expired rows
during maintenance and expire old backups separately. A restore rewinds
history. Anyone with database write access can alter it or bypass these
handlers, so local history cannot prove that no changes were omitted.
