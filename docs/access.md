# Account fields and permissions

<!-- {% raw %} -->

Start with the [authentication settings](running.md#optional-authentication).
For a complete working form, follow the [office register](examples.md#limit-editors-to-assigned-offices).
The snippets below assume an app-owned Flask Blueprint named `routes`.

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

Use `login_required` for any signed-in role. Use `roles_required` to
limit actions to specific roles. A shared-password session counts as Admin.
Decorated routes stay closed when authentication is disabled.

```python
from core.security import login_required, roles_required

@routes.get("/private")
@login_required
def private_page():
    return "Signed-in readers"

@routes.get("/reports/new")
@roles_required("admin", "editor")
def report_form():
    return "Editors and administrators"
```

With authentication enabled, include
`<input type="hidden" name="_csrf" value="{{ csrf_token() }}">` in POST forms
or send the token in `X-CSRF-Token`. Keep GET requests read-only.
Use `has_role('admin', 'editor')` in the view to show controls and check
the role independently on each protected route. A hidden button alone
cannot enforce permissions.

`current_account()` exposes the signed-in username and role. Named accounts
also include the ID, status and revision. Use `is_authenticated()` to
check for a signed-in visitor. Account management requires Admin. The
[inventory example](examples.md#named-roles) demonstrates a policy that
reserves record deletion for administrators.

## Optional access scopes

Use roles for actions and scopes for the parts of an app where those actions apply.
The starter ships without scope declarations. To enable them, define stable keys
and human-readable labels in `app/defaults.toml`. For example, an app storing
items in two locations could declare

```toml
[app.scopes]
# Nonblank scope label. Keep the key stable.
north = "North office"
# Nonblank scope label. Keep the key stable.
south = "South office"
```

Keys must match `[a-z0-9_-]+`. In `settings.toml`, the same table can override
existing labels with nonblank text, including translated names. Remove obsolete
overrides before startup. Changing a label preserves assignments. On named-account
startup, the server retires removed keys only after app and route validation,
database preparation and port binding succeed. A configuration check leaves
grants untouched. Successful removal permanently drops the grants from the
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

Import `get_settings` from `core.helpers`. `get_settings()["app"].get("scopes", {})` gives the
effective key-to-label mapping. For signed-in users, `current_account()["scopes"]`
is a sorted tuple of effective keys. Both `Accounts.create` and `Accounts.update`
accept `scopes=["north"]` as a keyword. Lists, tuples, sets and frozensets are
deduplicated. Bare strings, other types and unknown keys raise `AccountError`.
An empty collection clears grants. Omission preserves grants on an ordinary edit
and creates no explicit grants for a new account. Assignment changes revoke the
edited account's sessions.

### Move a desk between offices

Append this route to the [office register](examples.md#limit-editors-to-assigned-offices).
A role and one office assignment allow the request to reach the handler.
The update still needs permission for **both** offices. Checking the source,
ID and revision in the same statement also detects changes since the form opened.

```python
from core.security import scopes_required

@routes.post("/office/<office>/move")
@roles_required("admin", "editor")
@scopes_required("north", "south")
def move(office):
    destination = request.form["destination"]
    allowed = offices()
    if office not in allowed or destination not in allowed:
        abort(403)
    if destination == office:
        abort(400)
    with get_database().write() as db:
        result = db.execute(
            "UPDATE desks SET office=?, revision=revision+1 WHERE office=? AND id=? AND revision=?",
            (destination, office, request.form["id"], request.form["revision"]))
        if result.rowcount != 1:
            abort(409)
    return redirect(url_for("offices.index", office=destination))
```

In `desks.html`, insert the following **after** the edit form's closing
`</form>` inside the row loop. The example has exactly two offices.

```jinja
{% if offices|length == 2 %}
  {% set other = 'south' if office == 'north' else 'north' %}
  <form method="post" action="{{ url_for('offices.move', office=office) }}">
    <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
    <input type="hidden" name="id" value="{{ row.id }}">
    <input type="hidden" name="revision" value="{{ row.revision }}">
    <button name="destination" value="{{ other }}">Move to {{ offices[other] }}</button>
  </form>
{% endif %}
```

Restart and assign both offices to an Editor. Move a North desk to South.
It should disappear from North and appear in South. With only one office
assigned, the button disappears. The route itself rejects moves outside
the assignment. Apply the same office filter to any exports you add.

For more complex policies, such as
different roles per project, keep app-owned assignment tables keyed by the
stable named account ID. Clean up deleted account references and coordinate
restores of both stores. Shared-password sessions have no named account ID.

<!-- {% endraw %} -->
