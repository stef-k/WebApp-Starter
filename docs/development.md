# Build your own application

## Start in a named folder

Extract the **source** archive or use an unmodified starter checkout.
The native executable download is for running an app. From the starter
source directory, choose one of these Python 3.12 commands.

```sh
python create.py ../OfficeOrders
python create.py "../Office Sales" --name "Πωλήσεις"
```

Use `python3` on Linux if needed. The destination is relative to the
terminal's working directory. Its parent must exist. Choose a new folder
outside the starter. Even empty existing folders are refused.

The command runs offline before dependency installation. It copies a
known set of source files, including the inventory reference, the Greek
example and declared [UI languages](presentation.md#change-the-language-of-the-shared-ui). It prints
the new identity and location. The project inherits the trimmed folder
name unless you give a nonblank `--name`. Its generated ID is stored in
`app/defaults.toml`, the commented reference and the homepage theme key.

For the first example, run `cd ../OfficeOrders`. If you already have a generated
project, open its folder and skip creation. Follow
[Develop and build from source](#develop-and-build-from-source) to install
the dependencies. The first installation needs access to the required Python
packages, either online or from a local cache. Keep your routes, templates,
migrations and defaults under `app/`.

The starter stays reusable. Each generated project owns its own tests,
repository and CI. The starter's Git history, framework qualification
suite, local data and initializer stay behind.

## Choose the application ID once

Projects made with `create.py` already have a distinct ID. If you instead
customize a clone by hand, update the existing `[app]` section in
`app/defaults.toml` before first use. Match the title, branding and
`data-app` ID in `app/static/index.html`. Keep the other settings.

```toml
[app]
# Stable ID, 1–64 ASCII letters, digits, underscores or hyphens. Start with a letter or digit.
id = "acme-office-orders"
# Nonblank display name.
name = "Office Orders"
```

Choose a distinct ID for each app. Use 1–64 ASCII letters, digits, hyphens
or underscores, starting with a letter or digit. A short organization
prefix helps avoid collisions. Commit it with the source and keep it across
versions, builds and machines. Renaming a folder has no effect on this value.

- The ID determines the default data directory and archive prefix. Two
  copies with the same ID under one OS user share the default directory.
  Give independent installations separate absolute `--data-dir` paths.
- The account and business databases check application identity. Changing
  the ID after deployment can select a fresh directory or cause the original
  stores to be rejected. Restore the original ID and path if this happens.
- To rebrand, update `app.name` and the static homepage text. A local `settings.toml` cannot change the ID.
  When copying inventory, choose your own ID there too.

## Develop and build from source

Use Python 3.12 from the project directory. Run the build in a second terminal or stop the development server with Ctrl+C.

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

Once build dependencies are installed, repeat `./build.sh` on Linux
or `.\build.ps1` on Windows. Local builds require no Git checkout,
GitHub account or version number.

## Verify your build

After changing the ID, defaults or setting descriptions, build the starter
and compare `dist/webapp/settings.example.toml` with the project's
`settings.example.toml`. Copy the generated reference into the source root
and commit it with the defaults.
Leave the operator's active `settings.toml` alone.

Check the archive prefix against your ID. Extract it to a new folder
and run the packaged launcher with a disposable absolute `--data-dir`.
Verify the app name on the home and About pages before replacing the
starter routes. Add your own tests for custom behavior.

The starter and generated applications include offline guides in the archive’s
`docs/` folder. Edit `scripts/guides.txt` to choose which guides, screenshots
and deployment examples to ship. Use one whitespace-free path relative to `docs/` per line
and check local links after changing the list. The standalone inventory
example ships its own README.

### Optional releases for generated projects

Projects created with `create.py` include one manual workflow. Omit
`.github/workflows/release.yml` to keep builds entirely local.

1. Push the generated sources, including that workflow, to your own
   repository's default branch. Enable Actions and allow the publication
   job to write repository contents. Builds use read access. Check hosted
   runner availability and billing for your account.
2. Test your changes. The workflow packages your app and leaves custom
   tests and CI to you. Choose **Actions → Create Release → Run workflow**,
   select the default branch and enter an unused tag such as `v1.2.3`.
   Use `vMAJOR.MINOR.PATCH` with an optional suffix such as `-rc.1`.
   Tags starting with `v0.` or containing a hyphen produce prereleases.
3. Find the downloads in your repository's **Releases**, with the same
   visibility as the repository. Native runners build Windows x86-64 ZIP
   and Linux x86-64 and ARM64 tar.gz archives from one commit. Names use
   the configured ID, for example `acme-office-orders-linux-aarch64-v1.2.3.tar.gz`.
   Download the three archives and `SHA256SUMS` together and run
   `sha256sum --check SHA256SUMS` on Linux.

If the default branch moves during the build, run again at its new head.
If publication fails after tagging, inspect the tag and any partial
release. Existing tags cannot be reused.

To check packaging without publishing, put copies of the three unversioned
app archives built from the same revision in an otherwise empty
`release-check` directory. From that project's root, run
`python scripts/prepare_release.py v1.2.3 release-check --app`.
This validates the packages, renames the copies in place and writes
`SHA256SUMS`. Run the checksum command inside `release-check`.

## An independent example: equipment inventory

The base template defaults to a public static/dynamic demonstration with auth and the business database disabled. The separate [inventory app](examples.md#one-administrator-and-read-only-visitors) uses the same core; only its application defaults, schema, routes, logic and templates differ. It requires both optional services, keeps data and exports private by default, and demonstrates validation, Unicode-aware search, sorting, pagination, optimistic edit/delete checks and a native packaged application. Duplicate equipment names are permitted; inventory tags must be unique. Changing page size, server settings or access mode in settings.toml needs only a restart.

For optional change history, follow the [transactional audit example](audit-history.md) in a copy of the inventory source.

Build the example without changing the base app:

```sh
sh build.sh --example inventory
```

```powershell
.\build.ps1 --example inventory
```

The build stages a clean, independent app in a temporary directory, invokes the same native build pipeline and produces a separate inventory-example archive in release/. No database or credentials are bundled. Run it in an interactive terminal on first launch, set the administrator password, then use the browser.

## Create your own application

1. In your project, customize app/ with your own package (or start from examples/inventory/app/).
2. Keep your chosen `app.id` and set sensible defaults in `app/defaults.toml`. App-specific configuration belongs under `[app.settings]`. Document any app-specific values in optional `app/settings-help.toml` using the same key structure; the builder and runtime include these descriptions as comments in the generated reference. Never mutate the core to add a business rule.
3. Implement `register(app)` in `app/__init__.py` to register your Flask Blueprint(s) and validate the app settings. Add ordinary routes, templates, CSS/JS and app-owned SQL migrations as needed; use the documented utility functions.
4. Choose required features in application defaults and fail clearly if an administrator disables a capability your business app requires.
5. Test your routes and permissions. Run the same run and build scripts on each target platform. Keep private deployment settings/records outside the source tree and archives.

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

Keep both optional services disabled for this minimal route. Run locally, then build for the target operating system. The app-owned GET `/` route takes precedence over the default static index or welcome page. See `app/` and `examples/inventory/app/` for full examples, including register-time validation of required features.

## Document app-specific settings

For example, choose a business default in `app/defaults.toml`:

```toml
[app.settings]
# Records per page, integer from 1 to 100.
page_size = 25
```

And add its description in `app/settings-help.toml`:

```toml
[app.settings]
# Nonblank text documenting the range for operators.
page_size = "Records per page, integer 1–100."
```

The help file supplies descriptions only. Validate those constraints in `register(app)` or app code. The built-in generator comments every core field and merges the application's descriptions into both the bundled and regenerated `settings.example.toml`. Undocumented custom fields are labeled as app-defined; do not leave their allowed values for administrators to guess. See `examples/inventory/app/defaults.toml` and `examples/inventory/app/settings-help.toml`.

## Database transactions

Save SQL migrations as UTF-8. Use consecutive filenames under `app/migrations/`, starting with
`0001_initial.sql`. Add a new file for each change. Never edit a migration
already applied. Back up the data before upgrading. The server applies pending
SQL in a transaction and checks foreign keys before committing. Keep transaction
control, `ATTACH`, `DETACH` and `PRAGMA` out of migration files. Try the
[second migration in the office example](examples.md#limit-editors-to-assigned-offices).

Enable the [business database](running.md#optional-sqlite-and-backup)
and use the following inside an application context with the starter schema.

App-specific queries live in app code. Use parameterized SQL and let the context managers own transactions:

```python
from core.database import get_database

with get_database().read() as conn:
    rows = conn.execute("SELECT id, name FROM items ORDER BY name").fetchall()
with get_database().write() as conn:
    conn.execute("INSERT INTO items(name) VALUES (?)", ("Example",))
```

The write context commits on success and rolls back on error; both close connections. Do not manually commit or issue transaction-control statements inside a context. State-changing views also need appropriate authorization and validation; this utility does not expose a generic database web API. Business-level stale edit/version checks belong to the application.

See [private attachments](uploads.md) for staging files and linking them inside the same record transaction.

### Detect stale edits and deletes

Keep a revision column if you have one, as in the inventory app. For a fixed
schema, compare [record_snapshot](helpers.md#compare-a-stored-record) values.
No extra column is needed. A replacement with the same key and values, or
a change followed by a revert, is indistinguishable from an untouched row.
The digest proves neither identity nor permission.

Use a [fresh generated project](#start-in-a-named-folder) with dependencies
installed. In the existing `[features]` table in `app/defaults.toml`, set
`database = true` and `authentication = true`. Keep password mode.
Create `app/migrations/0002_rooms.sql` for this exercise.

```sql
CREATE TABLE rooms (id INTEGER PRIMARY KEY, name TEXT NOT NULL, note TEXT);
INSERT INTO rooms VALUES (-7, 'East', NULL);
```

Append this to `app/routes.py`. The admin can manage every room. For
restricted access, apply your own record permissions to both reads and
writes. Always use the authorized route key. The starter checks CSRF
before the POST view runs.

```python
import re
from flask import abort, request
from core.database import get_database
from core.helpers import record_snapshot


def room_state(conn, key):
    row = conn.execute("SELECT id, name, note FROM rooms WHERE id = ?", (key,)).fetchone()
    if row is None:
        abort(404)
    return row, record_snapshot((row["id"], row["name"], row["note"]))


@routes.route("/rooms/<int(signed=True):key>/<any(edit,delete):action>", methods=["GET", "POST"])
@roles_required("admin")
def change_room(key, action):
    if not -(2**63) <= key < 2**63:
        abort(404)
    db = get_database()
    if request.method != "POST":
        with db.read() as conn:
            row, token = room_state(conn, key)
        return render_template("room.html", action=action, name=row["name"], snapshot=token)

    tokens = request.form.getlist("snapshot")
    if len(tokens) != 1 or not re.fullmatch(r"[0-9a-f]{64}", tokens[0]):
        abort(400)
    name = request.form.get("name", "")
    if action == "edit" and not name.strip():
        return render_template("room.html", action=action, name=name, snapshot=tokens[0],
                               error="Enter a room name."), 400

    with db.write() as conn:
        _, current = room_state(conn, key)
        conflict = current != tokens[0]
        if not conflict:
            if action == "delete":
                result = conn.execute("DELETE FROM rooms WHERE id = ?", (key,))
            else:
                result = conn.execute("UPDATE rooms SET name = ? WHERE id = ?", (name, key))
            if result.rowcount != 1:
                abort(500)
    if conflict:
        return render_template("room.html", action=action, name=name, conflict=True), 409
    return "Room deleted." if action == "delete" else "Room saved."
```

Create `app/templates/room.html`. The original token survives a validation
error. No form is offered on conflict. Copy any draft before following
the link to review the current record.

<!-- {% raw %} -->

```jinja
{% extends "base.html" %}
{% block content %}
  <h1>{{ action|capitalize }} room</h1>
  {% if conflict %}
    <p role="alert">This room changed. Your request was not applied.</p>
    {% if action == "edit" %}<p>Your draft</p><pre>{{ name }}</pre>{% endif %}
    <a href="{{ request.path }}">Review the current room</a>
  {% else %}
    {% if error %}<p role="alert">{{ error }}</p>{% endif %}
    <form method="post" class="vstack gap-3">
      <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
      <input type="hidden" name="snapshot" value="{{ snapshot }}">
      {% if action == "edit" %}
        <label>Name <input class="form-control" name="name" value="{{ name }}"></label>
      {% else %}
        <p>Delete {{ name }}?</p>
      {% endif %}
      <button class="btn btn-primary">{{ action|capitalize }}</button>
    </form>
  {% endif %}
{% endblock %}
```

<!-- {% endraw %} -->

Start the app offline with `sh run.sh` or `.\run.cmd` and set a password.
Sign in at `/login`. Open `/rooms/-7/edit` in two tabs and `/rooms/-7/delete`
in a third. Save a new name in the first. Saving a different name in the
second or confirming deletion in the third should give HTTP 409. Review
the current room before making a new decision. An already removed room
gives 404. The write transaction locks before rereading and ends before
success is reported. No lock is held while someone fills out a form.

## Word documents

Add this example to `app/routes.py` on an existing `routes` blueprint with
[authentication enabled](access.md). The route permits administrators and
editors. Apply any record-level access checks before populating the document.

```python
from core.security import roles_required
from core.word import create_document, download_document

@routes.get("/inspection.docx")
@roles_required("admin", "editor")
def inspection():
    document = create_document()
    document.add_heading("Inspection", level=1)
    document.add_paragraph("Λογιστήριο & Office <A>")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Equipment"
    table.cell(0, 1).text = "00123"
    return download_document(document, "inspection.docx")
```

`create_document()` returns a fresh native `python-docx` document and works
outside Flask. Use the library directly for formatting and handle its editing
errors in your app. No Office installation or network service is required.

In a Flask request, `download_document(document, filename)` returns a DOCX
attachment. Choose a plain filename such as `Έλεγχος 1.docx` in your code.
The extension is case insensitive. Paths, control characters and missing
stems are rejected. Catch `core.word.WordExportError` for invalid filenames
or failed saves and show a generic message. Log the cause privately.

Limit records, text and image sizes before starting. The document and its
serialized bytes both occupy memory for each simultaneous export. The helper
saves no application output files.

For forms maintained by trusted staff, see [external Word templates](word-templates.md)
for a working inventory report with repeating rows and a conditional note.
See [formatted reports](word-templates.md#formatted-reports-and-photographs) for editor content and local images.

## Excel utility

Choose the response type before writing the handler.

| What the user needs | Helper | Result |
| --- | --- | --- |
| A single workbook | `to_xlsx` | Up to 10,000 data rows. A larger selection raises `ExcelExportError`. |
| Every matching record, even above that limit | [`to_xlsx_download`](helpers.md#complete-excel-downloads) | One XLSX up to 10,000 rows, then a ZIP containing numbered workbooks with repeated headers. |

Use this single-workbook example within an authorized Flask download handler.

```python
from flask import abort
from core.helpers import download_file
from core.excel import ExcelExportError, to_xlsx

try:
    data = to_xlsx(["Tag", "Name"], [("00123", "Desk")], sheet_name="Inventory")
except ExcelExportError as exc:
    abort(400, description=str(exc))
return download_file(data, "inventory.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
```

Pass labels and rows as ordered sequences or iterators, up to 64 columns
and 10,000 rows. Select mapping values in column order, for example
`(item["tag"], item["name"])`. A single text field needs a one-element tuple
such as `("Desk",)`. Bare strings, bytes, mappings and sets raise
`ExcelExportError` when used as rows.

Both Excel helpers require a nonempty worksheet title of at most 31 UTF-16
code units. For example, `Α` counts as one unit and `😀` counts as two.
Avoid XML control characters and `\ / : ? * [ ]`. An apostrophe is allowed
inside the title but cannot start or end it. Avoid Office escape sequences
in titles because some readers display `Sales_x0020_2026` as `Sales 2026`.

Pass large identifiers as strings. Numbers that overflow when written to the workbook
raise `ExcelExportError`. Pass them as text to preserve their digits. Strings
retain leading zeros and literal prefixes such as `=`, `+`, `-` and `@`.
Identifiers like `_x0041_` stay distinct from `A` even in spreadsheet readers
that interpret Office escape sequences.
Typed dates and timezone-free datetimes support 1900-03-01 through 9999-12-31.
Earlier dates can display differently across spreadsheet applications.
Timestamps are truncated to milliseconds to keep the original calendar day.
Pass `value.isoformat()` as text for earlier dates, timezone offsets or exact
microseconds. Earlier dates and timezone-aware values raise `ExcelExportError`
when passed directly.

Inventory exports all matching pages in the chosen order and asks the user
to narrow selections over 10,000 records. For a complete report in your own
app, start from the [download route](helpers.md#complete-excel-downloads).
Apply the same permissions and filters as the list query and use a stable
sort across the whole selection. Browser-only filters never reach this route.

The starter writes each plain worksheet directly into its workbook ZIP
entry so failed exports leave no temporary worksheet XML on disk. This uses
the writer and cell cleanup internals of pinned openpyxl 3.1.5. When
upgrading it, rerun `python -m pytest tests/test_excel.py` and check
workbook readback, failure cleanup and memory use across parts.

## CSV utility

Use `core.csv_export.to_csv(headers, rows)` for data interchange. The caller
must authorize access and select the columns and records. For example, inside
an authorized Flask handler, you can return a download like this.

```python
from flask import abort
from core.helpers import download_file
from core.csv_export import CsvExportError, to_csv

try:
    data = to_csv(["Tag", "Name"], [("00123", "Γραφείο")])
except CsvExportError as exc:
    abort(400, description=str(exc))
return download_file(data, "items.csv", mimetype="text/csv")
```

The helper returns a rewound `BytesIO` with UTF-8, no BOM, comma separators,
standard CSV quoting and CRLF record endings. Use ordered lists, tuples or
generators for headers, the row collection and each row. Both CSV and XLSX
reject mappings, sets, strings and binary buffers as field collections.
Supply 1–64 nonblank text headers
and up to 10,000 rows of the same width. Text retains leading zeros, quotes
and line breaks. `None` becomes an empty field, booleans use `true` or `false`,
finite integers and floats use locale-independent formatting, and dates and
naive datetimes use ISO format. Convert timezone-aware datetimes explicitly.

Invalid input raises `CsvExportError` before sending any bytes. Text starting
with `=`, `+`, `-` or `@` after leading whitespace is rejected in headers and
cells, including phone numbers such as `+30…`. Numeric negative values are
allowed. CSV carries no type information. Spreadsheet software can reinterpret
text and remove leading zeros. Choose XLSX for typed cells and literal strings.

## Architecture and extension points

See the [presentation guide](presentation.md) for extending navigation, forms and tables, replacing the layout, and styling pages with the bundled Bootstrap assets.

The core is platform-neutral. The business application imports a small set of reusable helpers; the core does not import business rules. It loads the application's registration function, registers fallback routes only where the app has not supplied them, and checks for route conflicts. For the same HTTP method, changing only a path parameter name does not create a distinct route. For example, `/orders/<int:id>` and `/orders/<int:order_id>` conflict. The default `<key>` and `<string:key>` also match the same route with the standard Flask converters.

```text
main.py                   CLI and startup
core/
  bootstrap.py            Flask factory and default route/static serving
  config.py               Configuration merging, validation and paths
  defaults.toml           Core defaults
  setting_help.py         Core settings descriptions
  english.toml            Built-in UI text and placeholders
  locales.py              Discovery and validation of UI translations
  server.py               Listener, browser launch and shutdown
  setup.py                First-run approval and setup reservation
  diagnostics.py          Rotating logs, error references and console fallback
  security.py             Authentication, role and scope decorators, CSRF
  accounts.py             Independent named-account storage
  account_views.py        Account management UI
  database.py             App-owned SQLite migrations, queries and backups
  helpers.py              IDs, record snapshots, messages, settings and downloads
  pagination.py           Page boundaries for ordered queries
  uploads.py              Optional private record attachments
  richtext.py             Rich field validation and Jinja body filter
  word.py                 Editable Word documents and DOCX downloads
  word_content.py         Shared rich text conversion for Word
  export_data.py          Shared field ordering, table limits and XML validation
  excel.py                Single workbooks and split Excel downloads
  csv_export.py           UTF-8 CSV interchange
  templates/              Default layout and account views
  presentation.py         Exact UI asset routes and default HTML errors
  ui/                     Bootstrap, themes, form controls, search and editor
app/
  __init__.py             register(app) integration entry
  defaults.toml           App identity, defaults and settings
  settings-help.toml      Optional app-specific setting descriptions
  locales/                Optional UI translations by locale
  routes.py               App-owned routes
  migrations/             Ordered app-owned SQL files (if needed)
  templates/              App-owned templates override core defaults
  static/                 App static assets
examples/inventory/       Independent sample business application
examples/locales/el.toml  Greek UI example
settings.example.toml     Generated reference
run.cmd / run.sh          Platform launchers
build.ps1 / build.sh      Native build wrappers
scripts/                  Build helpers and release tooling
```

See [configuration](configuration.md) for the order of overrides and how
to refresh a generated reference after changing application defaults.

The server reserves its port before setup and starts the configured workers
only after preparation succeeds. If you upgrade Waitress from 3.0.2, verify
that a listener can still bind with zero workers and that its
`task_dispatcher` and private `wasyncore` channel map can be closed after
failed startup. Repeated launches in one process must release the port and
leave no idle workers behind.

For GET `/`, an app-owned route takes precedence, then the static `index.html`, then the core welcome page. The shared layout uses locally bundled Bootstrap 5. You can replace it with ordinary Flask templates and your own CSS and JS. The starter does not infer a business schema or generate CRUD automatically. Keep customer-specific queries, validation, row-level permissions and UI in the app rather than editing the core.

The preview targets internal applications and developer experimentation. Use the test suite, verify your own deployment and authorization policies, and retain backups before putting real records into service.
