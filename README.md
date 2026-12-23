# WebApp-Starter

A small, reusable cross-platform Python web application starter built around Flask, Jinja and Waitress. Suitable for static websites, dynamic applications and internal line-of-business utilities, without requiring a separate database server, frontend build tools, container runtime or installer.

**Downloads:** [Releases](https://github.com/stef-k/WebApp-Starter/releases). CI builds and tests preview packages for Windows x86-64, Linux x86-64 and Linux ARM64. The starter provides configuration, web serving, optional authentication, SQLite, Excel and CSV exports and an inventory example. It is a starter for your own application, not an automatic CRUD generator.

**Guide:** [Run a package](#quick-start-for-users-and-administrators) · [Build from source](#develop-and-build-from-source) · [Authentication](#optional-authentication) · [Database and backups](#optional-sqlite-and-backup) · [Deployment and upgrades](#deployment-upgrading-and-releases) · [Architecture](#architecture-and-extension-points)

## Quick start for users and administrators

Choose a package from [Releases](https://github.com/stef-k/WebApp-Starter/releases):

- **webapp-starter:** starts as a public static/dynamic demonstration, with optional database and authentication disabled.
- **inventory-example:** working equipment catalog with search, CRUD, and both XLSX and CSV exports. It requires the business database and authentication; anonymous browsing is optional. It deliberately refuses to start if either required service is disabled.

Extract the archive into a program directory. Python is not required for the compiled executable. Run `run.cmd` on Windows or `./run.sh` on Linux. For a permanent office deployment, choose an absolute data directory and use the same path for both setup and every later launch. See [Deployment, upgrading and releases](#deployment-upgrading-and-releases).

For a fresh deployment with custom settings, create an empty data directory and copy the bundled `settings.example.toml` to `settings.toml` in it; edit the latter before starting the executable with `--data-dir`. Do not overwrite an existing deployment's settings. Public mode starts without a password prompt. In either authenticated mode, the server operator sets the first password in the local console before the application starts listening on the network. All subsequent visitors use the server's web address, not a local executable or database.

The default URL is `http://127.0.0.1:5003/` on the host. For other computers, deliberately configure the LAN binding (see deployment). To stop an interactive server press Ctrl+C.

### Choose an access policy

| Mode | `features.authentication` | `authentication.mode` | `authentication.require_login` | User journey |
| --- | --- | --- | --- | --- |
| Public | `false` | ignored | ignored | Open the site; no login or credential store. |
| Single administrator, anonymous viewers | `true` | `"password"` | `false` | Guests browse; admin logs in to manage protected features. |
| Named accounts | `true` | `"accounts"` | `true` | Admin creates users; each user logs in as Admin, Editor or Viewer. |

A shared-password site can also set `require_login = true` to make the entire site private. Named-account mode can intentionally allow anonymous access to otherwise open views with `require_login = false`. App-specific route checks always apply; the setting alone does not determine who may write or export. [Authentication and route examples](#optional-authentication) cover each mode.

On small screens open the navigation menu to find **Theme** and account actions. Auto follows your operating system. Light and Dark override it in this browser for this app. If browser storage is disabled, the selection lasts for the current page. All visual assets ship locally.

## Develop and build from source

**Developer prerequisites:** Python 3.12. Clone the repository or extract a source-code archive from a release tag, then work from that source directory. Use the compiled packages to run the examples; use source code to create or change an application and rebuild its executable. Runtime configuration overrides only the settings the application supports.

Linux:
```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
sh run.sh
# separate terminal
sh build.sh
```

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\run.cmd
# separate terminal
.\build.ps1
```

On first run, open the HTTP URL printed by the server (default http://127.0.0.1:5003/). The static homepage links to a dynamic Flask example at /about. Press Ctrl+C to stop the server. An app developer can register their own GET / in app/routes.py, replace the static index, or omit it and use the core welcome page.

The native executable and run launcher are in dist/webapp; portable archives are in release/ (Windows ZIP, Linux tar.gz). Extract and run the executable or native launcher; Python is not needed for a frozen package. Local builds target the development machine's OS and CPU architecture.

Both Linux architectures use native GitHub-hosted Ubuntu 22.04 runners with glibc 2.35. Choose `linux-aarch64` for ARM64 or `linux-x86_64` for x86-64. CI exercises the extracted packages over HTTP on the runner's loopback interface. A physical LAN, Raspberry Pi hardware and Raspberry Pi OS remain unverified. Check the package on your target system before deployment.

**Runtime settings:** the startup banner shows the persistent settings directory. Defaults are %LOCALAPPDATA%/webapp-starter on Windows and $XDG_DATA_HOME/webapp-starter (or ~/.local/share/webapp-starter) on Linux. For a deployment specify an absolute --data-dir path on each launch. Both launchers forward CLI arguments. The package's `settings.example.toml` is a complete, commented reference, including accepted core modes, ranges and descriptions for the app's documented settings. Only `settings.toml` in the data directory is active. The active file can stay small: list only the settings you want to override, or copy the reference for a first deployment and edit it. This keeps future defaults available for settings you did not override. The app creates `settings.toml` and regenerates `settings.example.toml` in that writable directory; it never writes to the program directory or automatically rewrites active settings.

For example, edit settings.toml and restart, without recompiling:

```toml
[server]
port = 5004
open_browser = true

[app]
name = "My Office App"

[app.settings]
about_text = "This text is controlled by configuration."
```

Visit `/about` to see the new behavior. app.id is chosen by developers in app/defaults.toml and determines the default data directory; it is not an administrator override. To validate configuration and route registration without starting the server or writing files, run the launcher or binary with `--check-config`. Authentication must already be initialized when it is enabled; this command does not create credentials or migrate databases. If settings.toml is accidentally deleted from an existing data directory, restore it from backup; the app stops safely rather than applying a new configuration.

Run source checks with `.venv/bin/python -m pytest -q` on Linux or `.\.venv\Scripts\python.exe -m pytest -q` on Windows (or activate the environment and run `python -m pytest -q`). After building, use the same virtual environment to run `python tests/smoke_package.py` extracts and runs the native package from another working directory and verifies that changing TOML changes behavior after restart. Run `python tests/smoke_services.py` for the optional services.

## Optional authentication

The same application can support three access modes: public (authentication disabled), a shared administrator password (anonymous browsing optional), or named accounts with fixed roles. Choose supported modes in the app defaults and administrator settings. A business app may require particular features or modes and reject an incompatible override. A private shared-password site can also require authentication for every page.

### Public site

```toml
[features]
authentication = false
database = false
```

This is the base starter's default. The database is independent: set `database = true` if a public dynamic app needs persistent business data. A protected route remains closed when authentication is disabled.

### Single administrator password

Set the app defaults or edit local `settings.toml` while the server is stopped. For the catalog-style journey (anonymous browsing and protected administration):

```toml
[features]
authentication = true

[authentication]
mode = "password"
require_login = false
session_minutes = 30
secure_cookie = false
```

In an interactive terminal, first activation prompts for a hidden, repeated password (minimum 12 characters). There is no default password. Login is at `/login` (password only). If launched unattended with no credential it exits with instructions. Use --non-interactive for Task Scheduler or systemd so service startup will never prompt. Run `webapp --set-password` (Windows: `webapp.exe --set-password`; source or packaged launchers also accept the flag) to initialize or rotate the password locally. Stop the old process before rotating; on restart the freshly generated session signing key invalidates old signed sessions. Missing/corrupt credentials never silently reset. The private auth.json file contains the salted scrypt hash and random session signing key, not the password. Keep the data directory readable only by the server administrator/service account.

With require_login=true all application pages and public files require authentication, except the login page. For an intentionally public read-only site set require_login=false and use the core route decorator on every view that must be private or may modify records:

```python
from core.security import login_required

@routes.get("/private")
@login_required
def private():
    return "Private data"
```

The base `/admin` demo uses `@roles_required("admin")`, which also works for the shared administrator password. A decorated route fails closed if auth is disabled. Authentication-enabled applications require CSRF tokens on all state-changing requests, including login and logout. Include `<input type="hidden" name="_csrf" value="{{ csrf_token() }}">` in POST forms or send that token as X-CSRF-Token. GET must not alter records. Login has bounded per-peer throttling, fixed-duration HttpOnly SameSite=Lax session cookies, and logout clears the browser session. Signed cookies captured during HTTP may still be replayable before expiration: HTTP is only for a trusted isolated LAN, not sensitive traffic. Deploy with a trusted HTTPS reverse proxy and set secure_cookie=true for sensitive use; there is no custom wire hashing. Never trust arbitrary forwarded client identities.

### Named accounts and lightweight RBAC

To use individual logins, set `[features] authentication = true` and:

```toml
[authentication]
mode = "accounts"
require_login = true
session_minutes = 30
secure_cookie = false
track_last_login = false
```

Set `track_last_login = true` in the existing `[authentication]` section of `settings.toml` and restart to show **Last successful sign-in** in the administrator account list and editor. Each successful named web login replaces one UTC timestamp (for example, `19/03/2025 08:42 UTC`). “No recorded login” means no timestamp has been saved. Existing accounts start with that value after the automatic startup upgrade.

Set it back to `false` and restart to hide the field and stop collection. Saved values remain in the account database and its backups. Ordinary page visits leave the timestamp unchanged. Tracking stores no history or IP addresses. A failed timestamp write logs a warning and allows sign-in, so the value can be stale.

This works even if the application has no business database. The core owns `.starter-accounts.sqlite` in the protected data directory. It is not part of the app schema, static assets or program package. On first interactive startup the administrator chooses the password for the initial `admin` username. To choose another initial username, use the local command `webapp --set-password --username myadmin` before starting the server. No default password, public signup or external identity service. Scheduled startup refuses to initialize credentials without an interactive console.

Log in at `/login` with the username and password. Visit `/admin/users` to create, edit, disable, reset and delete individual accounts. Usernames are ASCII letters/numbers/dots/underscores/hyphens, 1–64 characters, case-insensitive. Roles are `admin`, `editor` and `viewer`. The last enabled administrator cannot be disabled, demoted or deleted. Account mutations are checked in a SQLite write transaction, use revision checks and POST/CSRF. Administrators may manage other administrators as well. Each user may change their own password at `/account/password`; admin-set passwords should be shared securely and changed by the recipient. The app does not send emails. To recover an existing forgotten credential, stop the server and run `webapp --set-password --username existingname` locally; that resets only the named account without changing its role or enabled status. For a lost/corrupt account database restore a backup, never recreate the users automatically.

Administrators can set an optional **Display name** of up to 100 Unicode characters after trimming whitespace. Names can be shared. The signed-in header shows the display name and the account list keeps the unique username alongside it. Leave the field blank or clear it to follow the current username, including after a rename. Continue signing in with the username.

For developers, pass `display_name="Άννα"` to `Accounts.create` or `Accounts.update`. Omit it to create a blank value or keep the current one. The admin editor gets the stored value from `get_user`. The shared and inventory layouts use the effective name, available in Jinja as follows.

```jinja
{% if accounts_mode() and is_authenticated() %}
  <span>{{ current_account().display_name }}</span>
{% endif %}
```

Administrators can add optional **Notes** when creating or editing an account. Use up to 2,000 plain-text characters across multiple lines. Clear the field and save to remove the note. Saving an edit revokes that account’s sessions, even when only the note changes. Notes are private to administrators in the web interface. They are stored as plain text in the account database and its backups, so keep secrets out of them.

For developers, `Accounts.create(..., notes="Office coordinator")` and `Accounts.update(..., notes="")` accept an optional keyword. Omission creates a blank note or preserves the existing one on edit, including older forms. Line endings are normalized to LF. Only the administrator-authorized `get_user(actor, user_id)` returns notes. Account lists and `current_account()` omit them.

The account name and role are looked up server-side from an enabled account and its current session revision on each request. Password reset/change, user edit/disable/delete and role changes revoke old sessions for that account; already-authorized in-flight operations may finish. Named sessions also expire on server restart. Cookie protections, CSRF and the HTTPS caveat are the same as password mode; named mode also independently throttles normalized usernames so a successful viewer login cannot reset failed attempts against the administrator. The shared-password `auth.json` remains untouched when choosing accounts explicitly; no automatic migration or credential fallback. Plan a deliberate access-policy change while the server is stopped and back up configuration and all credential stores. Switching back to password mode intentionally requires reviewing/resetting the shared password before starting. Never use a weaker mode for a private app.

### App-owned role policy

Use `login_required` for any signed-in role, or explicitly declare allowed roles on each protected route. A shared-password session counts as `admin`, so the same app routes work in both authentication modes. Disabled authentication fails closed on decorated routes. The core does not automatically infer permissions from HTTP verbs or generate CRUD. Example:

```python
from core.security import roles_required

@routes.post("/items/create")
@roles_required("admin", "editor")
def create_item():
    ...
```

Templates use `has_role('admin', 'editor')` to show controls, but both GET and POST handlers must independently enforce their own permission. `current_account()` exposes the authenticated username/role (named accounts also expose ID, status and revision; no password hash); `is_authenticated()` is the common login check. Account management routes are always admin-only. If `require_login=false`, unprotected pages may intentionally be public; inventory still gates its writes and export. The inventory example uses admin for account management and record deletion, admin/editor for create, update and export, and all signed-in roles for read/search. Viewers cannot use edit/delete/export even by typing their URLs directly. Business-level row restrictions and any different role policy belong to the app.

### Optional access scopes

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

### Authentication backups

`--backup` snapshots each enabled SQLite store and prints separate paths, including the account database under `backups/accounts/` when named accounts are enabled. Stop writers for a coordinated restore, preserve original files and sidecars, and use a separate data directory for verification first. Restore the account snapshot as `.starter-accounts.sqlite` along with the intended local settings (and the business snapshot under its configured name if applicable). These are separate consistent snapshots, not a cross-database atomic snapshot; stop the app before a coordinated backup when the business model links records to accounts. Retain private `auth.json` if using or preserving the shared-password mode and protect all credential snapshots like the live store.

## Optional SQLite and backup

Add these values to settings.toml (merge into any existing feature table):

```toml
[features]
database = true

[database]
filename = "app.sqlite"
```

First use creates a database from app/migrations/0001_name.sql, etc. in order, within a transaction. The starter example creates an empty items table. No records are seeded. Existing databases have an application identity and schema version; append new SQL migration files in sequence, never edit applied migrations. Do not put BEGIN, COMMIT, PRAGMA or ATTACH in migration scripts. Invalid upgrades roll back; missing established databases, filename changes and incompatible versions are errors rather than new empty databases. Keep the database on local disk. Explicitly back up data before upgrades.

App-specific queries live in app code. Use parameterized SQL and let the context managers own transactions:

```python
from core.database import get_database

with get_database().read() as conn:
    rows = conn.execute("SELECT id, name FROM items ORDER BY name").fetchall()
with get_database().write() as conn:
    conn.execute("INSERT INTO items(name) VALUES (?)", ("Example",))
```

The write context commits on success and rolls back on error; both close connections. Do not manually commit or issue transaction-control statements inside a context. State-changing views also need appropriate authorization and validation; this utility does not expose a generic database web API. Business-level stale edit/version checks belong to the application.

Run the binary or launcher with --backup to make a uniquely named, integrity-checked snapshot in the data directory's backups/ folder using SQLite's online backup API (includes committed WAL changes). No existing file is overwritten. To restore, keep the working installation and verify a copy of the snapshot in a separate test data directory first. Stop every writer and preserve the original database and sidecars before an administrator performs an intentional restore. Restoring an older snapshot discards changes made afterward.

## An independent example: equipment inventory

The base template defaults to a public static/dynamic demonstration with auth and the business database disabled. The separate [inventory app](examples/inventory/README.md) uses the same core; only its application defaults, schema, routes, logic and templates differ. It requires both optional services, keeps data and exports private by default, and demonstrates validation, Unicode-aware search, sorting, pagination, optimistic edit/delete checks and a native packaged application. Duplicate equipment names are permitted; inventory tags must be unique. Changing page size, server settings or access mode in settings.toml needs only a restart.

For optional change history, follow the [transactional audit example](docs/audit-history.md) in a copy of the inventory source.

Build the example without changing the base app:

```sh
sh build.sh --example inventory
```

```powershell
.\build.ps1 --example inventory
```

The build stages a clean, independent app in a temporary directory, invokes the same native build pipeline and produces a separate inventory-example archive in release/. No database or credentials are bundled. Run it in an interactive terminal on first launch, set the administrator password, then use the browser. The repository's native CI runs both the base and inventory archives through real HTTP requests and checks the exported workbook. Run `python tests/smoke_inventory.py` and `python tests/smoke_accounts.py` after building the example.

### Create your own application

1. Copy the starter into a separate project. Replace app/ with your own package (or start from examples/inventory/app/).
2. Set a new stable `app.id` and sensible defaults in `app/defaults.toml`. App-specific configuration belongs under `[app.settings]`. Document any app-specific values in optional `app/settings-help.toml` using the same key structure; the builder and runtime include these descriptions as comments in the generated reference. Never mutate the core to add a business rule.
3. Implement `register(app)` in `app/__init__.py` to register your Flask Blueprint(s) and validate the app settings. Add ordinary routes, templates, CSS/JS and app-owned SQL migrations as needed; use the documented utility functions.
4. Choose required features in application defaults and fail clearly if an administrator disables a capability your business app requires.
5. Add application tests and adapt the example smoke checks to the new app. Run the same run and build scripts on each target platform. Keep private deployment settings/records outside the source tree and archives.

For a minimal dynamic app, you can start with these two files:

`app/__init__.py`:

```python
from .routes import routes


def register(app):
    app.register_blueprint(routes)
```

`app/routes.py`:

```python
from flask import Blueprint

routes = Blueprint("my_app", __name__)


@routes.get("/")
def index():
    return "Hello from my app"
```

Give it a new ID and name in `app/defaults.toml` (for example `my-app` and `My App` in the `[app]` table), keeping both optional services disabled for this minimal route. Run locally, then build for the target operating system. The app-owned GET `/` route takes precedence over the default static index or welcome page. See [the base app](app/) and [the inventory app](examples/inventory/app/) for full examples, including register-time validation of required features.

### Document app-specific settings

For example, choose a business default in `app/defaults.toml`:

```toml
[app.settings]
page_size = 25
```

And add its description in `app/settings-help.toml`:

```toml
[app.settings]
page_size = "Records per page, integer 1–100."
```

The help file contains descriptions, not runtime settings or validation rules. Validate those constraints in `register(app)` or app code. The built-in generator comments every core field and merges the application's descriptions into both the bundled and regenerated `settings.example.toml`. Undocumented custom fields are labeled as app-defined; do not leave their allowed values for administrators to guess. See the [inventory defaults](examples/inventory/app/defaults.toml) and [inventory help](examples/inventory/app/settings-help.toml).

### Excel utility

```python
from flask import send_file
from core.excel import to_xlsx

data = to_xlsx(["Tag", "Name"], [("00123", "Desk")], sheet_name="Inventory")
return send_file(data, as_attachment=True, download_name="inventory.xlsx",
                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
```

The utility accepts explicit headers and rows (up to 64 columns and 10,000 rows). All strings are literal Excel text, including values beginning with =, +, - or @; leading-zero identifiers remain strings. It rejects unsupported or lossy values rather than silently truncating them. It does not choose which records or users may export; the app must authorize those choices. The inventory export covers all matching rows, including pages beyond the current one.

### CSV utility

Use `core.csv_export.to_csv(headers, rows)` for data interchange. The caller
must authorize access and select the columns and records. For example, inside
an authorized Flask handler, you can return a download like this.

```python
from flask import abort, send_file
from core.csv_export import CsvExportError, to_csv

try:
    data = to_csv(["Tag", "Name"], [("00123", "Γραφείο")])
except CsvExportError as exc:
    abort(400, description=str(exc))
return send_file(data, as_attachment=True, download_name="items.csv", mimetype="text/csv")
```

The helper returns a rewound `BytesIO` with UTF-8, no BOM, comma separators,
standard CSV quoting and CRLF record endings. Supply 1–64 nonblank text headers
and up to 10,000 rows of the same width. Text retains leading zeros, quotes
and line breaks. `None` becomes an empty field, booleans use `true` or `false`,
finite integers and floats use locale-independent formatting, and dates and
naive datetimes use ISO format. Convert timezone-aware datetimes explicitly.

Invalid input raises `CsvExportError` before sending any bytes. Text starting
with `=`, `+`, `-` or `@` after leading whitespace is rejected in headers and
cells, including phone numbers such as `+30…`. Numeric negative values are
allowed. CSV carries no type information. Spreadsheet software can reinterpret
text and remove leading zeros. Choose XLSX for typed cells and literal strings.

## Deployment, upgrading and releases

The application does not need to be installed system-wide. Extract the appropriate native archive in a program directory, run the launcher or executable and use the URL it prints. Keep an explicit stable local data location for deployments. Choose the archive matching the host OS and architecture. The starter and inventory example each have separate Windows x86-64, Linux x86-64 and Linux ARM64 packages.

All persistent state lives on the **host**, not on the users' browser PCs. A deployment has the following files as applicable:

| File or directory | Purpose |
| --- | --- |
| `settings.toml` | Active administrator overrides. |
| `settings.example.toml` | Regenerable configuration reference. |
| `auth.json` | Shared-password hash and session signing key. |
| `.starter-accounts.sqlite` | Named account identities, hashes, roles, status and revisions. |
| `app.sqlite` / configured database filename | Application-owned records, independent of accounts. |
| `backups/` | Checked business snapshots; account snapshots under `backups/accounts/`. |

The host service account needs appropriate access to the data directory. Restrict its permissions to that account and authorized administrators. Neither the database nor this directory should be exposed as static assets or a network share. Default directories are per-user; a service running under a different Windows account has a different default directory, so choose an explicit absolute path.

For access from other computers, explicitly set the binding and port in local `settings.toml`:

```toml
[server]
host = "0.0.0.0"
port = 5003
open_browser = false
```

Bind only on an intended interface and restrict the host firewall to intended LAN clients. Visitors open `http://<server-name-or-LAN-IP>:5003/` in their browser. The stock server listens on loopback by default. For sensitive authenticated access, use a trusted HTTPS reverse proxy and set `authentication.secure_cookie = true`; do not expose unencrypted credentials/session cookies across an untrusted network. If using a proxy on the same host, prefer keeping the origin listener on loopback. Keep the data and service private.

For a service or scheduled task, follow the [unattended startup guide](docs/deployment.md) in the source tree. It includes a systemd unit, Windows Task Scheduler settings and verification steps.

For unattended start, use the same local account and absolute `--data-dir` every time. Initialize authentication in an interactive terminal first. The --non-interactive flag ensures a scheduled process never waits for a password prompt. Disable server.open_browser for service operation.

Example administrative commands (change paths to your own installation):

Windows:
```powershell
& 'C:\Office\WebApp\webapp.exe' --data-dir 'C:\OfficeData\WebApp' --non-interactive
```

In Task Scheduler use the absolute executable as the program and the two flags as arguments, under the intended server account. Use a protected data directory and allow only an intended LAN binding in the firewall.

Linux:
```sh
/opt/webapp/webapp --data-dir /var/lib/webapp --non-interactive
```

For a systemd service use that command as ExecStart, run under a dedicated non-root service account with permission only to the chosen local data directory, and use Restart=on-failure. For a personal user service choose a data path within that user's local home instead. Do not copy SQLite over an SMB/NFS network share. Configure a trusted HTTPS reverse proxy for sensitive authenticated remote access.

### Upgrade without moving data

1. Use --backup for a verified SQLite snapshot. Also preserve the small private settings/credential files and the original program package. If neither the business database nor named accounts is enabled, there is no active SQLite store to snapshot. Back up active settings and any retained credential state separately.
2. Stop the old application and every database writer. Verify that it has shut down. Never run old and new application versions side by side against live data during cutover.
3. Extract the new package into a separate program directory. Keep the **same** absolute --data-dir and application id; do not copy old configuration into the public static directory.
4. Run the new program once interactively. It validates existing data and applies ordered SQL migrations transactionally. A missing configured database or incompatible version stops startup. Existing settings and credentials are not overwritten.
5. Verify the records and ordinary user workflows. If needed, a deleted settings.example.toml is regenerated from the new defaults on startup; an existing reference stays as-is until deliberately removed. Never delete active settings.toml.

In named-account mode, normal server startup upgrades v1, v2 and v3 account stores, including restored snapshots. Existing accounts keep their notes (blank on v1) and assignments to still-declared scopes (available since v3). Display names start blank, preserving the username in the header. Before starting, `--check-config` reports a pending upgrade and `--backup` can still snapshot the old store. Neither command migrates it. The account and business databases have independent transactions.

If upgrading fails, inspect the reported error. A transactional migration failure rolls back the SQL changes. If a newer schema has successfully been applied, an older executable refuses to start against it. Do not try to downgrade the database by editing its version number.

To verify a restore, create a **separate** data directory: copy your saved private settings and any shared-password credential state, then copy the verified business snapshot to the configured database filename and the named-account snapshot (if enabled) to `.starter-accounts.sqlite`. Run the appropriate native version against this test directory (use a different port or stop the live server). Verify records independently before planning a production restore. A restore from an earlier snapshot is not a lossless rollback after additional records have been written.

The release gate includes native upgrade and independent restore exercises. The test data and synthetic migrations used by those exercises are not distributed.

### Maintainer release process

The Cross-platform quality workflow runs all source tests, native builds, the baseline/optional-service/inventory/named-account HTTP smoke checks, and the two-version upgrade exercise on Windows and Linux. A manual run on `main` with the optional `release_tag` input empty only qualifies; it does not publish. A maintainer can explicitly run it with an unused version tag to publish only after all three native jobs pass. The release step validates main and the six qualified archives, creates a new immutable tag at the tested commit, and publishes versioned assets plus SHA256SUMS. Existing tags are not overwritten. Tags starting with `v0.` are preview/prerelease releases. The workflow never changes repository visibility.

## Architecture and extension points

See the [presentation guide](docs/presentation.md) for extending navigation, forms and tables, replacing the layout, and updating the pinned Bootstrap assets.

The core is platform-neutral. The business application imports a small set of reusable helpers; the core does not import business rules. It loads the application's registration function, registers fallback routes only where the app has not supplied them, and checks for route conflicts.

```text
main.py                   CLI and startup
core/
  bootstrap.py            Flask factory and default route/static serving
  config.py               Configuration merging, validation and paths
  defaults.toml           Core defaults
  setting_help.py         Core settings descriptions
  server.py               Waitress serving
  security.py             Authentication, role and scope decorators, CSRF
  accounts.py             Independent named-account storage
  account_views.py        Account management UI
  database.py             App-owned SQLite migrations, queries and backups
  excel.py                Safe XLSX export
  csv_export.py           UTF-8 CSV interchange
  templates/              Default layout and account views
  presentation.py         Exact UI asset routes and default HTML errors
  ui/                     Local Bootstrap distribution, theme script and styles
app/
  __init__.py             register(app) integration entry
  defaults.toml           App identity, defaults and settings
  settings-help.toml      Optional app-specific setting descriptions
  routes.py               App-owned routes
  migrations/             Ordered app-owned SQL files (if needed)
  templates/              App-owned templates override core defaults
  static/                 App static assets
examples/inventory/       Independent sample business application
settings.example.toml     Generated reference
run.cmd / run.sh          Platform launchers
build.ps1 / build.sh      Native build wrappers
tests/                    Source and native package checks
scripts/                  Build and release helpers
```

Effective configuration is merged in order: **core defaults → app defaults → administrator settings.toml**. Missing individual settings inherit defaults. Put app-specific settings under `[app.settings]`; do not change app identity after deployment. The runtime regenerates a missing reference file with comments, not active settings. Existing reference files are preserved until deliberately deleted, so older deployments can delete just the reference to get the new descriptions. Missing established data or credentials is an explicit error, never a new blank installation.

For GET `/`, an app-owned route takes precedence, then the static `index.html`, then the core welcome page. The shared layout uses locally bundled Bootstrap 5. You can replace it with ordinary Flask templates and your own CSS and JS. The starter does not infer a business schema or generate CRUD automatically. Keep customer-specific queries, validation, row-level permissions and UI in the app rather than editing the core.

The preview targets internal applications and developer experimentation. Use the test suite, verify your own deployment and authorization policies, and retain backups before putting real records into service.
