# Account fields and permissions

<!-- {% raw %} -->

Start with the [authentication settings](running.md#optional-authentication).
The examples assume an app-owned Flask Blueprint named `routes`.

## Account fields

For developers, pass `display_name="Άννα"` to `Accounts.create` or `Accounts.update`. Omit it to create a blank value or keep the current one. The admin editor gets the stored value from `get_user`. The shared and inventory layouts use the effective name, available in Jinja as follows.

```jinja
{% if accounts_mode() and is_authenticated() %}
  <span>{{ current_account().display_name }}</span>
{% endif %}
```

For developers, `Accounts.create(..., notes="Office coordinator")` and `Accounts.update(..., notes="")` accept an optional keyword. Omission creates a blank note or preserves the existing one on edit, including older forms. Line endings are normalized to LF. Only the administrator-authorized `get_user(actor, user_id)` returns notes. Account lists and `current_account()` omit them.

With `track_last_login = true`, the administrator's `list_users` and
`get_user` results include `last_login` as formatted UTC text or `None`.
When disabled, the key is absent. Session accounts never include it.
Only a successful named web sign-in attempts to record the time. Password
resets, failed logins, ordinary requests and account edits leave it alone.
Recording the time preserves the account revision and other sessions.

## App-owned role policy

Use `login_required` for any signed-in role, or explicitly declare allowed roles on each protected route. A shared-password session counts as `admin`, so the same app routes work in both authentication modes. Disabled authentication fails closed on decorated routes. The core does not automatically infer permissions from HTTP verbs or generate CRUD. Example:

```python
from core.security import roles_required

@routes.post("/items/create")
@roles_required("admin", "editor")
def create_item():
    ...
```

Templates use `has_role('admin', 'editor')` to show controls, but both GET and POST handlers must independently enforce their own permission. `current_account()` exposes the authenticated username/role (named accounts also expose ID, status and revision; no password hash); `is_authenticated()` is the common login check. Account management routes are always admin-only. If `require_login=false`, unprotected pages may intentionally be public; inventory still gates its writes and export. The inventory example uses admin for account management and record deletion, admin/editor for create, update and export, and all signed-in roles for read/search. Viewers cannot use edit/delete/export even by typing their URLs directly. Business-level row restrictions and any different role policy belong to the app.

## Optional access scopes

Use roles for actions and scopes for the parts of an app where those actions apply.
The starter ships without scope declarations. To enable them, define stable keys
and human-readable labels in `app/defaults.toml`. For example, an app storing
items in two locations could declare

```toml
[app.scopes]
north = "North office"
south = "South office"
```

Keys must match `[a-z0-9_-]+`. In `settings.toml`, the same table can override
existing labels with nonblank text, including translated names. Remove obsolete
overrides before startup. Changing a label preserves assignments. On normal
named-account startup, removing a key permanently drops its grants from the
active store, including when you remove the final key. Adding the key again
requires a fresh assignment. Review restored backups for historical grants.

Administrators assign scopes by checkbox in account management. Editors and
Viewers start with none. Named and shared-password Admins automatically have all
declared scopes. Promotion clears explicit grants. On demotion, select the
desired grants, leaving all boxes unchecked for no access to scoped routes.
Unscoped routes retain their existing policy.

Use `has_scope("north")` in Python or Jinja to check exact membership. In Python,
import it from `core.security`. `@scopes_required("north", "south")` requires
**any** matching key. Unknown keys never grant access. Anonymous requests and
disabled authentication follow `roles_required` behavior. Empty decorator
arguments raise `ValueError`. No permissions are inferred from URLs.

`current_app.config["STARTER_SETTINGS"]["app"].get("scopes", {})` gives the
effective key-to-label mapping. For signed-in users, `current_account()["scopes"]`
is a sorted tuple of effective keys. Both `Accounts.create` and `Accounts.update`
accept `scopes=["north"]` as a keyword. Lists, tuples, sets and frozensets are
deduplicated. Bare strings, other types and unknown keys raise `AccountError`.
An empty collection clears grants. Omission preserves grants on an ordinary edit
and creates no explicit grants for a new account. Assignment changes revoke the
edited account's sessions.

The application owns the data rules. This example assumes an app table
`items(id, location, name)` with a location key per record. Apply the same
filter to exports and read or edit forms. Check the actual stored source and
the requested destination within the write transaction.

```python
from flask import abort, request
from core.database import get_database
from core.security import current_account, has_scope, roles_required, scopes_required

@routes.get("/items")
@roles_required("admin", "editor", "viewer")
@scopes_required("north", "south")
def items():
    keys = current_account()["scopes"]
    placeholders = ",".join("?" for _ in keys)
    with get_database().read() as conn:
        rows = conn.execute(
            f"SELECT id, name FROM items WHERE location IN ({placeholders})", keys
        ).fetchall()
    return [dict(row) for row in rows]

@routes.post("/items/<int:item_id>/move")
@roles_required("admin", "editor")
@scopes_required("north", "south")
def move(item_id):
    destination = request.form.get("location", "")
    with get_database().write() as conn:
        item = conn.execute("SELECT location FROM items WHERE id = ?", (item_id,)).fetchone()
        if item is None:
            abort(404)
        if not has_scope(item["location"]) or not has_scope(destination):
            abort(403)
        conn.execute("UPDATE items SET location = ? WHERE id = ?", (destination, item_id))
    return "", 204
```

Use the existing CSRF token for POST forms and check record revisions when
applicable. If the app also declares unrelated scopes, restrict the allowed
location keys to the app's location set. For more complex policies, such as
different roles per project, keep app-owned assignment tables keyed by the
stable named account ID. Clean up deleted account references and coordinate
restores of both stores. Shared-password sessions have no named account ID.

<!-- {% endraw %} -->
