# WebApp-Starter

A small, reusable cross-platform Python web application starter built around Flask, Jinja and Waitress. Suitable for static websites, dynamic applications and internal line-of-business utilities, without requiring a separate database server, frontend framework, container runtime or installer.

**Status:** [v0.1.0 private preview](https://github.com/stef-k/WebApp-Starter/releases/tag/v0.1.0) passed native Windows/Linux and two-version upgrade qualification. The next revision adds optional named accounts and fixed roles. This project is independent of Phone Catalog.

### Unit 1 quick start

The bootstrap, default/static routes, application registration, editable TOML and native launch/build wrappers are implemented. Authentication and SQLite are optional; leave both disabled for a static site.

**Developer prerequisites:** Python 3.12. Run from this checkout:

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

The native executable and run launcher are in dist/webapp; portable archives are in release/ (Windows ZIP, Linux tar.gz). Extract and run the executable or native launcher; Python is not needed for a frozen package. CI builds each platform on its own OS. Linux builds are native x86-64 on the CI's Ubuntu 22.04 baseline; broader Linux distro/CPU compatibility is not claimed. A development-machine build inherits its native OS/architecture compatibility.

**Runtime settings:** the startup banner shows the persistent settings directory. Defaults are %LOCALAPPDATA%/webapp-starter on Windows and $XDG_DATA_HOME/webapp-starter (or ~/.local/share/webapp-starter) on Linux. For a deployment specify an absolute --data-dir path on each launch. Both launchers forward CLI arguments. The package's reference file is safe to copy, but only settings.toml in the data directory is active. The app creates settings.toml and regenerates settings.example.toml in that writable directory; it never writes to the program directory or automatically rewrites active settings.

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

Visit /about to see the new behavior. app.id is chosen by developers in app/defaults.toml and determines the default data directory; it is not an administrator override. To validate configuration without starting the server or writing files, run the launcher or binary with --check-config. If settings.toml is accidentally deleted from an existing data directory, restore it from backup; the app stops safely rather than applying a new configuration.

Run source checks with `python -m pytest -q` in the activated environment. After building, `python tests/smoke_package.py` extracts and runs the native package from another working directory and verifies that changing TOML changes behavior after restart. Run `python tests/smoke_services.py` for the optional services.

## Optional authentication

The same application can support three access modes: public (authentication disabled), a shared administrator password (anonymous browsing optional), or named accounts with fixed roles. Choose supported modes in the app defaults and administrator settings. A private shared-password site can also require authentication for every page.

### Single administrator password

Edit the local settings.toml, stop any running instance, then restart:

```toml
[features]
authentication = true

[authentication]
mode = "password"
require_login = true
session_minutes = 30
secure_cookie = false
```

In an interactive terminal, first activation prompts for a hidden, repeated password (minimum 12 characters). There are no defaults. If launched unattended with no credential it exits with instructions. Use --non-interactive for Task Scheduler or systemd so service startup will never prompt. Run `webapp --set-password` (Windows: `webapp.exe --set-password`; source or packaged launchers also accept the flag) to initialize or rotate the password locally. Stop the old process before rotating; on restart the freshly generated session signing key invalidates old signed sessions. Missing/corrupt credentials never silently reset. The private auth.json file contains the salted scrypt hash and random session signing key, not the password. Keep the data directory readable only by the server administrator/service account.

With require_login=true all application pages and public files require authentication, except the login page. For an intentionally public read-only site set require_login=false and use the core route decorator on every view that must be private or may modify records:

```python
from core.security import login_required

@routes.get("/private")
@login_required
def private():
    return "Private data"
```

The /admin demo uses this decorator. A decorated route fails closed if auth is disabled. Authentication-enabled applications require CSRF tokens on all state-changing requests, including login and logout. Include `<input type="hidden" name="_csrf" value="{{ csrf_token() }}">` in POST forms or send that token as X-CSRF-Token. GET must not alter records. Login has bounded per-peer throttling, fixed-duration HttpOnly SameSite=Lax session cookies, and logout clears the browser session. Signed cookies captured during HTTP may still be replayable before expiration: HTTP is only for a trusted isolated LAN, not sensitive traffic. Deploy with a trusted HTTPS reverse proxy and set secure_cookie=true for sensitive use; there is no custom wire hashing. Never trust arbitrary forwarded client identities.

### Named accounts and lightweight RBAC

To use individual logins, set `[features] authentication = true` and:

```toml
[authentication]
mode = "accounts"
require_login = true
session_minutes = 30
secure_cookie = false
```

This works even if the application has no business database. The core owns `.starter-accounts.sqlite` in the protected data directory. It is not part of the app schema, static assets or program package. On first interactive startup the administrator chooses the password for the initial `admin` username. To choose another initial username, use the local command `webapp --set-password --username myadmin` before starting the server. No defaults, public signup or external identity service. Scheduled startup refuses to initialize credentials without an interactive console.

Log in with the username and password. Visit `/admin/users` to create, edit, disable, reset and delete individual accounts. Usernames are ASCII letters/numbers/dots/underscores/hyphens, 1–64 characters, case-insensitive. Roles are `admin`, `editor` and `viewer`. The last enabled administrator cannot be disabled, demoted or deleted. Account mutations are checked in a SQLite write transaction, use revision checks and POST/CSRF. Administrators may manage other administrators as well. Each user may change their own password at `/account/password`; admin-set passwords should be shared securely and changed by the recipient. The app does not send emails. To recover an existing forgotten credential, stop the server and run `webapp --set-password --username existingname` locally; that resets only the named account without changing its role or enabled status. For a lost/corrupt account database restore a backup, never recreate the users automatically.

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

The base template remains a static/dynamic demonstration with optional auth and database disabled. The separate [inventory app](examples/inventory/README.md) uses the same core; only its application defaults, schema, routes, logic and templates differ. It requires both optional services, keeps data and Excel exports private by default, and demonstrates validation, Unicode-aware search, sorting, pagination, optimistic edit/delete checks and a native packaged application. Duplicate equipment names are permitted; inventory tags must be unique. Changing page size, server settings or access mode in settings.toml needs only a restart.

Build the example without changing the base app:

```sh
sh build.sh --example inventory
```

```powershell
.\build.ps1 --example inventory
```

The build stages a clean, independent app in a temporary directory, invokes the same native build pipeline and produces a separate inventory-example archive in release/. No database or credentials are bundled. Run it in an interactive terminal on first launch, set the administrator password, then use the browser. The repository's native CI runs both the base and inventory archives through real HTTP requests and checks the exported workbook. Run `python tests/smoke_inventory.py` after building the example.

### Develop your own application

1. Copy the starter into a separate project. Replace app/ with your own package (or start from examples/inventory/app/).
2. Set a new stable app.id and sensible defaults in app/defaults.toml. App-specific configuration belongs under app.settings. Never mutate the core to add a business rule.
3. Implement register(app) to register your Flask Blueprint(s) and validate the app settings. Add ordinary routes, templates, CSS/JS and app-owned SQL migrations as needed; use the documented utility functions.
4. Choose required features in application defaults and fail clearly if an administrator disables a capability your business app requires.
5. Add application tests and adapt the example smoke checks to the new app. Run the same run and build scripts on each target platform. Keep private deployment settings/records outside the source tree and archives.

### Excel utility

```python
from flask import send_file
from core.excel import to_xlsx

data = to_xlsx(["Tag", "Name"], [("00123", "Desk")], sheet_name="Inventory")
return send_file(data, as_attachment=True, download_name="inventory.xlsx",
                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
```

The utility accepts explicit headers and rows (up to 64 columns and 10,000 rows). All strings are literal Excel text, including values beginning with =, +, - or @; leading-zero identifiers remain strings. It rejects unsupported or lossy values rather than silently truncating them. It does not choose which records or users may export; the app must authorize those choices. The inventory export covers all matching rows, including pages beyond the current one.

## Deployment, upgrading and releases

The application does not need to be installed system-wide. Extract the appropriate native archive in a program directory, run the launcher or executable and use the URL it prints. Keep an explicit stable local data location for deployments. Windows and Linux remain equal targets: CI compiles each independently and tests the actual extracted executable. The supported native preview packages are Windows x86-64 and Linux x86-64 (Ubuntu 22.04 build baseline); an ARM or other distro build is not implicitly qualified.

For unattended start, use the same local account and absolute --data-dir every time. Initialize authentication in an interactive terminal first. The --non-interactive flag ensures a scheduled process never waits for a password prompt. Disable server.open_browser for service operation.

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

1. Use --backup for a verified SQLite snapshot. Also preserve the small private settings/credential files and the original program package. Without SQLite, no database backup is needed.
2. Stop the old application and every database writer. Verify that it has shut down. Never run old and new application versions side by side against live data during cutover.
3. Extract the new package into a separate program directory. Keep the **same** absolute --data-dir and application id; do not copy old configuration into the public static directory.
4. Run the new program once interactively. It validates existing data and applies ordered SQL migrations transactionally. A missing configured database or incompatible version stops startup. Existing settings and credentials are not overwritten.
5. Verify the records and ordinary user workflows. If needed, a deleted settings.example.toml is regenerated from the new defaults on startup; an existing reference stays as-is until deliberately removed. Never delete active settings.toml.

If upgrading fails, inspect the reported error. A transactional migration failure rolls back the SQL changes. If a newer schema has successfully been applied, an older executable refuses to start against it. Do not try to downgrade the database by editing its version number.

To verify a restore, create a **separate** data directory: copy your saved private settings and credential state, then copy the verified snapshot to the configured database filename. Run the appropriate native version against this test directory (use a different port or stop the live server). Verify records independently before planning a production restore. A restore from an earlier snapshot is not a lossless rollback after additional records have been written.

The CI upgrade exercise builds a second, disposable native inventory variant with a synthetic additive migration. It proves settings and credentials survive, revisions are not reconstructed, new code refuses a failing migration without partial schema work, an old executable refuses the newer schema, and a snapshot restores independently without modifying the live database. These fixtures never enter the distributed archives.

### Release process

The Cross-platform quality workflow runs all source tests, native builds, the baseline/optional-service/inventory HTTP smoke checks, and the two-version upgrade exercise on Windows and Linux. A manual run on main with the optional release_tag input empty only qualifies; it does not publish. A maintainer can explicitly run it with a new version such as v0.1.0 to publish only after both native jobs pass. The release step validates main and the four qualified archives, creates a new immutable tag at the tested commit, and publishes versioned assets plus SHA256SUMS. Existing tags are not overwritten. V0 assets are preview/prerelease releases. The workflow never changes repository visibility.

## Design principles

- Windows and Linux are first-class targets. Core application code is platform-neutral; launcher and packaging differences stay at the edges.
- Sane defaults, explicitly overridable by the application and administrator; no hidden registration order or runtime monkey-patching.
- Optional utilities are initialized only when needed. A static site needs neither SQLite nor login.
- The developer writes ordinary Flask routes, templates and business rules. The starter handles the repetitive infrastructure instead of inventing another web framework.
- Source and release packages contain no real data, local settings, passwords, database sidecars or session secrets.

## Proposed layout

    main.py                 # CLI and process entry point
    core/
      bootstrap.py          # Flask application factory and composition
      config.py             # Defaults, validation and path resolution
      defaults.toml         # Canonical core defaults, included in package
      server.py             # Waitress startup, shutdown and browser launch
      security.py           # Optional authentication and route protection
      accounts.py           # Core-owned named accounts and fixed-role checks
      account_views.py       # Reusable account management and password UI
      database.py           # Optional SQLite connections, migrations, backup
      excel.py              # Optional safe XLSX export
      templates/            # Default layout/welcome/error views
    app/
      __init__.py           # App registration interface
      defaults.toml         # Application defaults and custom settings
      routes.py             # Application-owned routes
      logic.py              # Application-specific rules
      schema.sql            # Optional app-owned schema
      templates/
      static/               # Public assets only
    settings.example.toml   # Generated reference, safe to regenerate
    examples/               # Static site and unrelated inventory demonstration
    tests/
    scripts/                # Native Windows and Linux launch/build helpers
    .github/workflows/      # Cross-platform checks and packaging

The only integration point is the bootstrap/composition root, which loads the app explicitly. The app uses documented core utilities, but the core services do not import inventory or other business logic. Flask Blueprints are the normal route-registration mechanism; keep custom behavior in ordinary Python.

## Configuration and startup

Effective configuration is merged in order: core defaults → app defaults → administrator settings.toml. App-specific defaults and the canonical core defaults are bundled resources. Missing individual settings inherit defaults. Type-check known settings, report invalid combinations, preserve intentionally disabled features, and keep app-specific settings namespaced.

The generated settings.example.toml contains the complete documented defaults and can be recreated atomically if deleted; it is not the writable runtime configuration. A fresh install can initialize settings.toml as needed. Do not overwrite existing administrator settings; if active settings or a configured database are missing from an existing deployment, fail clearly instead of assuming a fresh installation. Explicit recovery only. No silent auto-reset of authentication, database paths or credentials.

Resolve bundled program resources separately from a stable, administrator-selectable writable data directory. Database, backups, settings, credentials and logs live outside public assets. Relative paths resolve consistently regardless of working directory. Loopback is the default binding; LAN binding is explicit. Never expose the persistent directory through static file serving.

Startup: parse CLI → load and validate settings/paths → initialize enabled services → register business routes and hooks → add missing defaults → validate route conflicts → start Waitress. Application factory can be tested independently of network startup.

## Default behavior

For GET /, prefer an explicit business route. If absent, serve the public static index.html if it exists. Otherwise use the built-in welcome page. Register the fallback only when no app root GET route has been declared; do not register competing handlers. Support ordinary public asset paths with safe file resolution; missing files return 404. App routes are explicit and custom templates take precedence over defaults. Detect conflicting routes and reserved authentication endpoints rather than silently replacing protections.

- Static site: no database or auth services; public HTML/CSS/JS.
- Dynamic site: normal Flask routes and templates; optional data utilities.
- LOB app: enable storage, auth and utilities behind explicitly chosen access rules. No schema-to-CRUD generator in V0; CRUD queries and validation belong to the app.

## Small utility set

- Authentication: salted password hashing through Werkzeug, local CLI --set-password with hidden repeated input, persistent random session secret, timeout, CSRF protection for state-changing requests, explicit login-required routes and safe logout. Defaults must not expose configured private records or exports. No custom wire hashing or encryption protocol. HTTP on a trusted LAN is explicitly unencrypted; document how an administrator may use a normal HTTPS reverse proxy. Treat sensitive deployments and credentials in transit as requiring TLS; never claim hashing replaces it.
- SQLite: parameterized queries, explicit connection lifetime, transactions, ordered schema versions and tested backups/restores. Keep SQLite on local disk, not a network share. Protect updates against stale writes where the app needs them. Migrations must fail safely and never recreate a missing configured database.
- Excel: export explicitly supplied columns and records, preserve values such as leading-zero identifiers, write untrusted strings as literal text rather than formulas. The app decides who can export and what data is included.
- Web helpers: shared layout, feedback/errors, form patterns, search, pagination. App-specific validation and queries remain in app code.
- Diagnostics: configuration check, basic health status and non-sensitive logging. Optional admin CLI --backup and --check-config; no mutation through diagnostics.

## V0 roadmap and acceptance

1. Platform-neutral bootstrap, startup, paths and regenerating TOML defaults. Static demo runs without storage or login; app-defined index wins; configuration and route conflicts fail clearly.
2. Optional auth and SQLite utilities with regression tests, then a small inventory app demonstrating create/read/update/delete, validation, search and safe Excel export without changing core.
3. Native launchers and reproducible release packaging for Windows and Linux, documented setup and service/autostart options, CI on both systems. Do not require Windows-specific modules in core.
4. Independent install/upgrade acceptance: use throwaway v1 inventory data, launch v2 from a different program directory against the same stable data directory, verify records/settings survive and restore a consistent backup to a separate test directory. Failure must not erase the existing database or permit incompatible versions to write it. A backup restore after new writes is not lossless rollback.

## Documentation to complete with implementation

Provide tested quick starts for both developers (create a new app from the template, use the registration API, override defaults, write routes and tests, package) and administrators (extract, run, first-run setup, configuration, LAN/HTTPS, paths, backups, upgrades and recovery). Include complete static and inventory examples. Document actual tested commands and supported OS versions rather than promising untested support. No production-ready claim until acceptance passes.

