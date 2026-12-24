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
known set of source files, including the inventory reference, and prints
the new identity and location. The project inherits the trimmed folder
name unless you give a nonblank `--name`. Its generated ID is stored in
`app/defaults.toml`, the commented reference and the homepage theme key.

Change into the destination and continue with
[Develop and build from source](#develop-and-build-from-source).
The starter stays reusable. Each generated project owns its own tests,
repository and CI. The starter's Git history, framework qualification
suite, local data and initializer stay behind.

### Alternative for starter contributors

To keep the starter history, Git accepts the destination as its last argument.
Run this from the parent directory with access to the repository.

```sh
git clone https://github.com/stef-k/WebApp-Starter.git office-orders
cd office-orders
git remote rename origin upstream
```

The rename keeps the starter as `upstream`. Add your own repository as
`origin` before pushing. Review the inherited release workflow first.

## Choose the application ID once

Projects made with `create.py` already have a distinct ID. If you instead
customize a clone by hand, update the existing `[app]` section in
`app/defaults.toml` before first use. Match the title, branding and
`data-app` ID in `app/static/index.html`. Keep the other settings.

```toml
[app]
id = "acme-office-orders"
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
and commit it with the defaults. The upstream tests check that they agree.
Leave the operator's active `settings.toml` alone.

Check the archive prefix against your ID. Extract it to a new folder
and run the packaged launcher with a disposable absolute `--data-dir`.
Verify the app name on the home and About pages before replacing the
starter routes. Add your own tests for custom behavior.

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

### Framework checks in the original starter only

From the project directory, use the Python interpreter in the build
environment. On Windows substitute `.\.venv\Scripts\python.exe` for
`.venv/bin/python`.

```sh
.venv/bin/python -m pytest -q
.venv/bin/python tests/smoke_package.py
.venv/bin/python tests/smoke_services.py
```

The smoke checks extract the program, run it from another directory,
change settings across restarts and exercise authentication and backups.

The upstream workflow, `scripts/prepare_release.py` without `--app` and
`tests/test_prepare_release.py` expect both original IDs and all three
platforms. The upstream smoke checks also expect the original archive
names. Keep these checks in the starter. A local build needs no workflow.

## An independent example: equipment inventory

The base template defaults to a public static/dynamic demonstration with auth and the business database disabled. The separate [inventory app](../examples/inventory/README.md) uses the same core; only its application defaults, schema, routes, logic and templates differ. It requires both optional services, keeps data and exports private by default, and demonstrates validation, Unicode-aware search, sorting, pagination, optimistic edit/delete checks and a native packaged application. Duplicate equipment names are permitted; inventory tags must be unique. Changing page size, server settings or access mode in settings.toml needs only a restart.

For optional change history, follow the [transactional audit example](audit-history.md) in a copy of the inventory source.

Build the example without changing the base app:

```sh
sh build.sh --example inventory
```

```powershell
.\build.ps1 --example inventory
```

The build stages a clean, independent app in a temporary directory, invokes the same native build pipeline and produces a separate inventory-example archive in release/. No database or credentials are bundled. Run it in an interactive terminal on first launch, set the administrator password, then use the browser. The upstream starter’s native CI runs both the base and inventory archives through real HTTP requests and checks the exported workbook. In the original starter only, run `python tests/smoke_inventory.py` and `python tests/smoke_accounts.py` after building the example.

## Create your own application

1. In your project, customize app/ with your own package (or start from examples/inventory/app/).
2. Keep your chosen `app.id` and set sensible defaults in `app/defaults.toml`. App-specific configuration belongs under `[app.settings]`. Document any app-specific values in optional `app/settings-help.toml` using the same key structure; the builder and runtime include these descriptions as comments in the generated reference. Never mutate the core to add a business rule.
3. Implement `register(app)` in `app/__init__.py` to register your Flask Blueprint(s) and validate the app settings. Add ordinary routes, templates, CSS/JS and app-owned SQL migrations as needed; use the documented utility functions.
4. Choose required features in application defaults and fail clearly if an administrator disables a capability your business app requires.
5. Add application tests and use the upstream smoke checks as examples. Run the same run and build scripts on each target platform. Keep private deployment settings/records outside the source tree and archives.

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

Keep both optional services disabled for this minimal route. Run locally, then build for the target operating system. The app-owned GET `/` route takes precedence over the default static index or welcome page. See [the base app](../app/) and [the inventory app](../examples/inventory/app/) for full examples, including register-time validation of required features.

## Document app-specific settings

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

The help file contains descriptions, not runtime settings or validation rules. Validate those constraints in `register(app)` or app code. The built-in generator comments every core field and merges the application's descriptions into both the bundled and regenerated `settings.example.toml`. Undocumented custom fields are labeled as app-defined; do not leave their allowed values for administrators to guess. See the [inventory defaults](../examples/inventory/app/defaults.toml) and [inventory help](../examples/inventory/app/settings-help.toml).

## Database transactions

Enable the [business database](../README.md#optional-sqlite-and-backup)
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

Use this within an authorized Flask download handler.

```python
from flask import send_file
from core.excel import to_xlsx

data = to_xlsx(["Tag", "Name"], [("00123", "Desk")], sheet_name="Inventory")
return send_file(data, as_attachment=True, download_name="inventory.xlsx",
                 mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
```

The utility accepts explicit headers and rows (up to 64 columns and 10,000 rows). All strings are literal Excel text, including values beginning with =, +, - or @; leading-zero identifiers remain strings. It rejects unsupported or lossy values rather than silently truncating them. It does not choose which records or users may export; the app must authorize those choices. The inventory export covers all matching rows, including pages beyond the current one.

## CSV utility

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

## Architecture and extension points

See the [presentation guide](presentation.md) for extending navigation, forms and tables, replacing the layout, and updating the pinned Bootstrap assets.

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
  uploads.py              Optional private record attachments
  richtext.py             Rich field validation and Jinja body filter
  word.py                 Editable Word documents and DOCX downloads
  word_content.py         Shared rich text conversion for Word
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
tests/                    Source and native package checks (upstream only)
scripts/                  Build helpers and upstream release tooling
```

Effective configuration is merged in order: **core defaults → app defaults → administrator settings.toml**. Missing individual settings inherit defaults. Put app-specific settings under `[app.settings]`; do not change app identity after deployment. The runtime regenerates a missing reference file with comments, not active settings. Existing reference files are preserved until deliberately deleted, so older deployments can delete just the reference to get the new descriptions. Missing established data or credentials is an explicit error, never a new blank installation.

For GET `/`, an app-owned route takes precedence, then the static `index.html`, then the core welcome page. The shared layout uses locally bundled Bootstrap 5. You can replace it with ordinary Flask templates and your own CSS and JS. The starter does not infer a business schema or generate CRUD automatically. Keep customer-specific queries, validation, row-level permissions and UI in the app rather than editing the core.

The preview targets internal applications and developer experimentation. Use the test suite, verify your own deployment and authorization policies, and retain backups before putting real records into service.

## Maintainer release process

In the original starter, the Cross-platform quality workflow runs all source tests, native builds, the baseline/optional-service/inventory/named-account HTTP smoke checks, and the two-version upgrade exercise on Windows and Linux. A manual run on `main` with the optional `release_tag` input empty only qualifies; it does not publish. A maintainer can explicitly run it with an unused version tag to publish only after all three native jobs pass. The release step validates main and the six qualified archives, creates a new immutable tag at the tested commit, and publishes versioned assets plus SHA256SUMS. Existing tags are not overwritten. Tags starting with `v0.` are preview/prerelease releases. The workflow never changes repository visibility.
