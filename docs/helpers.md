# Developer helper reference

<!-- {% raw %} -->

Use these helpers in your application code. A Flask route already has both
an application context and a request context. Standalone Python functions
below work without either. You can import only what you use.

[Utilities](#everyday-utilities) · [Record snapshots](#compare-a-stored-record) · [Settings](#settings-and-storage) ·
[Messages](#starter-messages) · [Diagnostics](#report-a-failure) · [Pagination](#paginate-a-filtered-list) · [Access](#accounts-and-permissions) ·
[Templates](#jinja-and-forms) · [Alerts and flashes](#alerts-and-flash-messages) · [Dialogs and prompts](#dialogs-and-prompts) ·
[Browser helpers](#browser-helpers) · [Uploads](#private-attachments) ·
[Editor](#rich-text) · [Downloads](#downloads-and-spreadsheets) · [Large Excel reports](#complete-excel-downloads) ·
[Word](#word-documents)

## Everyday utilities

These functions work outside Flask and require no feature flags.

```python
from core.helpers import generate_id, normalize_text, format_file_size, utc_now, format_date

record_id = generate_id()
label = normalize_text("  Office\t  North ")  # "Office North"
size = format_file_size(1536)                # "1.5 KiB"
created = utc_now()
display = format_date(created, "%d/%m/%Y")
```

| Call | Result |
| --- | --- |
| `generate_id()` | Random UUID4 string with 32 lowercase hexadecimal characters. Use a unique constraint for stored IDs. Keep your [application ID](development.md#choose-the-application-id-once) stable across builds. |
| `record_snapshot(values)` | A 64-character lowercase SHA-256 digest for comparing raw fields. See [detect stale edits and deletes](development.md#detect-stale-edits-and-deletes). |
| `normalize_text(text)` | A single-line string in Unicode NFC. Trims and collapses whitespace while preserving case and accents. Use for labels. Keep passwords and multiline content unchanged. |
| `format_file_size(size)` | Text in bytes or binary units with up to one decimal place. A negative or noninteger byte count raises `ValueError`. |
| `utc_now()` | Timezone-aware UTC datetime. Use `.isoformat()` for a timestamp with an explicit offset. |
| `format_date(value, pattern="%Y-%m-%d")` | Calls `strftime` on a date or datetime. Supply an explicit pattern for other formats. Convert timezones before formatting. |

### Compare a stored record

Use `record_snapshot` when the table has no revision column. Pass a
nonempty plain tuple or list with the record key
first, then each field to compare in a fixed order. Only built-in signed
64-bit integers, Unicode strings without surrogate code points and `None`
are accepted. Booleans, SQLite rows and other shapes or values raise
`ValueError`. Select explicit raw fields, keeping whitespace, line endings,
accents and the difference between SQL NULL and empty text intact.

```python
from core.helpers import record_snapshot

token = record_snapshot((row["id"], row["name"], row["note"]))
```

Send the token in a hidden field on the edit or delete form. Keep it through
validation errors. Inside the write transaction, read the current record
again and compare its token before changing anything. Follow the
[two-tab example](development.md#detect-stale-edits-and-deletes) to handle
a missing record or preserve a conflicting edit.

Lists and tuples give the same digest. The helper hashes the UTF-8 bytes of
`json.dumps(values, ensure_ascii=True, separators=(",", ":"))`. A token
carries no authority. Always check permissions and CSRF separately.

## Starter messages

Use `starter_text(key, /, **values)` in a Flask application context or call it
directly in a Jinja template.

```python
from core.helpers import starter_text

label = starter_text("pagination.summary", page=2, pages=5)
```

```jinja
<p>{{ starter_text("pagination.summary", page=2, pages=5) }}</p>
```

The result is plain text such as `Page 2 of 5`. Let Jinja escape it.
An unknown key raises `KeyError`. Missing or surplus named arguments raise
`ValueError`. See [supported keys](presentation.md#supported-keys) and the
[Greek example](presentation.md#change-the-language-of-the-shared-ui).

## Report a failure

`core.helpers.get_logger()` needs a Flask application context. Calling it
outside one raises `RuntimeError`. Each serving app has its own writer.
Use constant developer messages with `debug`, `info`, `warning`, `error` or
`critical`, for example `get_logger().info("Import complete")`. These use
operation `app`, phase `runtime` and result `message`. Free text cannot be
automatically sanitized. Keep paths, inputs, exception text, SQL, tokens
and personal data out of messages and event labels.

When the application handles a failure, report it once and return a response.
Use `get_logger().event(level, operation, phase, result, *, error=None, status=None, write_outcome="none")`.
This example assumes the route's exception handler confirmed a rollback.

```python
from core.helpers import get_logger

reference = get_logger().event("ERROR", "save", "database", "failed",
                               error=exc, status=503, write_outcome="rolled_back")
message = "Could not save your changes. Please try again later."
if reference:
    message += f" Reference {reference}"
return message, 503
```

- Use a configured severity name in uppercase and stable operation, phase and
  result labels of 1–40 lowercase ASCII letters, digits or underscores.
  Invalid required values produce a fixed logging error. Optional `error`
  and `status` default to `None`. Use a caught exception and a status from
  100 to 599. The active request supplies its method when available.
  Choose `none` (default), `rolled_back`, `committed` or `unknown` for
  `write_outcome` based on what actually happened. Invalid optional values
  are ignored. Messages and optional details may be shortened or omitted
  to keep every line under 1 KiB.
- Each call returns the reference on delivery or `None` if inactive, below
  the configured level or delivery failed. A bare `create_app` has an
  inactive writer. Logging never controls whether to commit or retry.
- An uncaught request exception automatically produces one ERROR event
  while diagnostics are active. A custom 500 handler can reuse
  `getattr(g, "starter_error_reference", None)` with `g` imported from Flask.
  An overridden `starter_error.html` receives `error_reference`. Show it only
  when present. The [standalone error page](presentation.md#recover-when-the-error-page-breaks)
  reuses that reference if the shared template fails.
  Deliberate HTTP errors and exceptions handled earlier do not produce
  automatic events. Avoid reporting and then raising the same failure.

Try [finding a rejected export](diagnostics.md#trace-a-rejected-export) in inventory.

## Settings and storage

In a route or an application context, use the [effective configuration](configuration.md).

```python
from core.helpers import get_settings, get_data_dir

title = get_settings()["app"]["name"]
documents = get_data_dir() / "documents"
```

`get_settings()` returns the shared settings dictionary. Treat it as read-only.
`get_data_dir()` returns the active persistent directory as a `Path`, including
any command-line override. Neither creates files. Both raise `RuntimeError`
outside an application context. During startup, `register(app)` can read
`app.config["STARTER_SETTINGS"]` directly before a context exists.

In `register(app)`, call `core.presentation.require_templates(app, "about.html")`
after registering your routes. Pass additional filenames as separate arguments.
Startup and `--check-config` load these templates without rendering them. Update
the list when replacing the demo views. Static-only apps can omit the call.

For standalone tools, `from core.config import load_settings, ConfigError`.
`load_settings(root=None, data_dir=None)` accepts keyword-only paths, validates
configuration and returns a `Settings` object with `.values`, `.defaults` and
`.data_dir`. Use an absolute data path. Invalid settings raise `ConfigError`.
Leave initialization and migrations to normal startup.

With `features.database = true`, import `get_database` from `core.database`.
It returns the active database or raises `RuntimeError` when unavailable.
Use `with get_database().read() as conn` for one read snapshot or
`with get_database().write() as conn` for a transaction that commits on
success and rolls back on exceptions. Catch database errors outside the block.
See [transactions](development.md#database-transactions) and
[backups](backups.md) for operational guidance.

## Paginate a filtered list

Filter on the server when the browser receives one page at a time. If the
page already contains all authorized rows, use [instant filtering](#browser-helpers).

Append this route to `examples/inventory/app/routes.py` in a fresh source project.
Build the [inventory application](development.md#an-independent-example-equipment-inventory)
after adding both files.
The count and rows share a snapshot and identical filters. For scoped lists,
include the same permission restrictions in both queries.

```python
from flask import render_template, request
from core.database import get_database
from core.pagination import paginate
from core.security import login_required

@routes.get("/locations")
@login_required
def locations():
    location = request.args.get("location", "")
    requested = request.args.get("page", 1, type=int)
    with get_database().read() as conn:
        total = conn.execute(
            "SELECT count(*) FROM equipment WHERE location = ?", (location,)
        ).fetchone()[0]
        pagination = paginate(total, requested, per_page=25)
        rows = conn.execute(
            "SELECT tag, name FROM equipment WHERE location = ? "
            "ORDER BY name, id LIMIT ? OFFSET ?",
            (location, pagination.limit, pagination.offset),
        ).fetchall()
    return render_template("locations.html", rows=rows, pagination=pagination)
```

Save this as `locations.html` in the inventory template folder.
Try `/locations?location=Office` with matching equipment.

```jinja
{% extends "base.html" %}
{% from "components/pagination.html" import render_pagination %}
{% block content %}
  <h1>Equipment by location</h1>
  {% for row in rows %}
    <p>{{ row.tag }} · {{ row.name }}</p>
  {% else %}
    <p>No matching equipment.</p>
  {% endfor %}
  {{ render_pagination(pagination) }}
{% endblock %}
```

`paginate(total, page=1, per_page=25)` works independently of Flask and SQL.
It returns a `Pagination` object with `total`, `page`, `per_page`, `pages`,
`limit`, zero-based `offset`, `has_prev`, `has_next`, `prev_page` and
`next_page`. Missing neighbors are `None`. Page numbers clamp to the valid
range, with page 1 for an empty list. Noninteger arguments raise `TypeError`.
Negative totals and sizes below one raise `ValueError`.

`render_pagination(pagination)` uses the current GET request. It replaces
`page`, retains repeated filters and sorting, and hides for a single page.
Small screens show the page summary and directional controls. Use
`{{ starter_page_url(2) }}` for a custom query-only link. Omit `page` from
a new search form so changed filters start on page one.

## Accounts and permissions

Use these in a request. Enable authentication for protected routes.
See [access control](access.md) for roles, scope declarations and record checks.

```python
from core.security import roles_required, scopes_required, current_account

@routes.get("/north/reports")
@roles_required("admin", "editor")
@scopes_required("north")
def north_reports():
    return {"user": current_account()["username"]}
```

Import the following names from `core.security`. The query functions also
work directly in Jinja.

| Call | Behavior |
| --- | --- |
| `accounts_mode()`, `is_authenticated()` | Boolean checks for named-account mode and a signed-in visitor respectively. |
| `current_account()` | Account mapping or `None`. A shared password supplies an administrator. Named users also have an ID, revision and display name. |
| `has_role(*roles)`, `has_scope(key)` | Match any listed role or one exact effective scope. Both return false for anonymous visitors. |
| `@login_required` | Require sign-in. Anonymous GET and HEAD requests redirect to login. Other anonymous methods receive 403. Disabled authentication gives 503. |
| `@roles_required(*roles)`, `@scopes_required(*keys)` | Require login and any listed role or scope respectively. Stack for both checks. Denied access gives 403. Empty lists, invalid roles or blank keys raise `ValueError`. |
| `csrf_token()` | Session token for a form field named `_csrf` or the `X-CSRF-Token` header. Available in Jinja with authentication enabled. Python raises `RuntimeError` when disabled. |

### Named account operations

The built-in screens handle ordinary administration. In a named-account
request, `from flask import current_app` and use
`store = current_app.extensions["starter_accounts"]`. Pass
`actor = current_account()`. Admin methods recheck the actor. For example,
`store.list_users(actor)` returns account dictionaries without private notes.

| Method on the store | Purpose |
| --- | --- |
| `get_user(actor, user_id)` | Return editable fields including notes, or `None`. |
| `create(actor, username, password, role, *, notes="", scopes=(), display_name="")` | Create an enabled account. |
| `update(actor, user_id, expected, username, role, enabled, *, notes=None, scopes=..., display_name=...)` | Edit with the original revision as `expected`. Omit optional fields to preserve them subject to role changes. |
| `reset(actor, user_id, expected, password)`, `delete(actor, user_id, expected)` | Reset a password or remove an account using the original revision. |
| `change_password(actor, old_password, new_password)` | Change the signed-in user's own password. |

Writes return `None`. Catch `AccountError` from `core.accounts` for invalid
input, stale edits or rejected operations. Refresh stale forms before retrying.

## Jinja and forms

Extend `base.html` for the shared layout. Override `title`, `styles`,
`navigation` and `content`. Use `{{ starter_name }}` for the configured
application name. See [layout and themes](presentation.md).

For authenticated POST forms, `starter_form.html` supplies CSRF and buttons.
Override `heading`, `introduction` and `fields` as needed. Pass `error`,
`submit`, `cancel` and `destructive` to customize feedback and controls.

```jinja
{% extends "starter_form.html" %}
{% block title %}New item{% endblock %}
{% block fields %}
  <label for="name">Name</label>
  <input class="form-control" id="name" name="name" required>
{% endblock %}
```

### Alerts and flash messages

[Try both workflows](feedback.md) in a generated project using `base.html`.

| Entry point | Use |
| --- | --- |
| `from flask import flash` then `flash("Saved.", "success")` | Requires authentication enabled for sessions. Redirect to a dynamic page. Set `starter_flash_dismissible` or `starter_flash_auto_dismiss` to true at the top of its template to opt in. |
| `{% import "components/feedback.html" as feedback with context %}` then `feedback.alert(message, category="info", dismissible=false, auto_dismiss=false)` | Render plain text immediately, even without sessions. Both APIs support info, success, warning and error. Only info and success qualify for timed dismissal. |

### Dialogs and prompts

Use `{% import "components/dialogs.html" as ui with context %}` in a page
extending `base.html`. [Try the complete workflow](feedback.md#show-messages-and-collect-input).
Each call adds its own button and content. Use a unique ID per call.

| Entry point | Use |
| --- | --- |
| `ui.message(id, trigger, title, text)` | Show plain text and Close. No login or form required. |
| `ui.prompt(id, trigger, title, action, field, label, value='', kind='text', choices=(), required=false, submit=none, error=none)` | Request text, textarea or select input. For select, give unique string value and label pairs. Unmatched values select a blank option. Required selects place the empty choice first. |
| `{% call ui.form_dialog(id, trigger, title, action, submit=none, error=none) %}…{% endcall %}` | Supply your own labelled controls inside a shared POST form. |

Both form macros require authentication enabled. Use a local action from
`url_for` and read `request.form` in the protected handler. Pass `submit` to
replace Save. Cancel and Close use the shared language settings.

For [validation and recovery](feedback.md#correct-a-rejected-submission),
render the same page with a nonblank `error` on the rejected dialog and
pass the submitted `value` or bind your custom fields. The first rejected
dialog opens with focus on its error. Without scripts, edit the inline form.

## Browser helpers

These features use local assets. Choose them per page or form. The examples
use `base.html`. If you [replace the layout](presentation.md#replace-the-layout),
include the corresponding assets yourself.

| Task | How to enable it | What to expect |
| --- | --- | --- |
| [Confirm an action](presentation.md#confirm-a-post-with-one-shared-dialog) | Include `components/confirm.html` once outside the forms. Give each action its own POST form and a disabled button with `data-starter-confirm="Delete this item?"`. | Cancel returns focus. Confirm submits the original form with native validation. |
| [Block a second click or Enter](presentation.md#prevent-repeated-submissions) | Add `data-starter-submit-once` to a same-window POST form or use `{% set submit_once = true %}` in a child of `starter_form.html`. | The form shows a pending message. Set `data-pending-label` on a custom form to change it. Omit the guard for downloads. |
| [Filter a full table or grid](presentation.md#filter-a-fully-loaded-table) | Mark records with `data-search-row` and individual text fields with `data-search-cell`. Bind the input once using the module below. | Only matching rows remain visible. The server query and export selection stay unchanged. |

The [sample deletion forms](presentation.md#try-both-modes-offline) combine
the first two controls. The form becomes busy only after confirmation.
Keep authorization, CSRF, validation and stale-record checks on the server.

In a `<script type="module">` after the table, pass a labelled, initially
disabled text input, the results container and a visible fallback notice.

```javascript
import {bindTableSearch} from '/_starter/table-search.js';

const directory = bindTableSearch(
  document.querySelector('#directory-query'),
  document.querySelector('#directory'),
  document.querySelector('#unavailable')
);
```

By default the trimmed query matches part of any marked cell, ignoring
case. Pass `{normalize: text => text.toLowerCase()}` as a fourth argument
to supply your own matching rule. Call `directory.refresh()` after changing
rows or cell text. The [directory example](presentation.md#filter-a-fully-loaded-table)
includes the markup and a Greek name search.

## Private attachments

Enable uploads, authentication and the business database. Authorize the
record and its relationship to each upload on the server. In a request,
import these functions from `core.uploads`. For example, after checking
equipment access, use `get_attachments("equipment", item_id)`.

| Call | Result |
| --- | --- |
| `save_upload(file, *, draft)` | Stage one Flask file for a signed-in session and app-issued draft. Returns pending `Upload` metadata. |
| `commit_upload(conn, upload_id, *, draft, entity_type=None, entity_id=None)` | Claim the file in the record write transaction. Supply both owner fields or maintain your own links. Returns committed metadata. |
| `get_upload(upload_id, *, draft=None)` | Metadata or `None`. Pending content requires the original session and draft. |
| `get_attachments(entity_type, entity_id)` | Committed metadata in creation order. |
| `download_upload(upload_id, *, draft=None, inline=False)` | Flask download response. Inline display requires a supported image. |
| `read_image(upload_id)` | Verified committed image bytes for an authorized record. |
| `delete_upload(conn, upload_id)` | Request removal in the same write transaction after removing the last application link. Returns `None`. |

`Upload` exposes `id`, `name`, `mime`, `size`, `created_at`, `uploader`,
`state`, `entity_type` and `entity_id`. Handle `UploadError.status` as shown
in the [working attachment example](uploads.md).

## Rich text

Use the offline [editor](richtext.md) with a textarea marked
`data-rich-editor`. Text works without uploads. Import from `core.richtext`.

```python
from core.richtext import sanitize_html, editor_html, image_ids

clean = sanitize_html("<p>Inspection <strong>complete</strong></p>")
references = image_ids(clean)
description = editor_html(clean)
```

- `sanitize_html(value)` returns cleaned HTML for storage. Validate and
  authorize the unique upload IDs returned by `image_ids(clean_html)`
  before saving. The list preserves first appearance.
- `editor_html(value)` returns cleaned text for an autoescaped textarea.
  Catch `RichTextError` on invalid or oversized input.
- `{{ description | richtext }}` renders cleaned body markup. The filter
  returns empty markup on missing or invalid content. Supply
  `richtext(image_url=authorized_url)` for local images. The template
  filter ignores the resolver when uploads are off.

## Downloads and spreadsheets

Build the stream outside Flask if desired. Deliver it in an authorized route.

```python
from core.excel import to_xlsx
from core.helpers import download_file

def inventory_download():
    data = to_xlsx(["Tag", "Item"], [("00123", "Desk")])
    return download_file(data, "inventory.xlsx")
```

- `core.helpers.download_file(content, filename, mimetype=None)` returns a
  Flask attachment. Supply bytes or an open `BytesIO` and a plain filename.
  The stream is rewound and closed after delivery. A path as content raises
  `TypeError`. An empty name or path as filename raises `ValueError`.
  Flask infers the media type when omitted.
- `core.excel.to_xlsx(headers, rows, *, sheet_name="Records")` returns a
  rewound `BytesIO` with literal text cells. Dates start at 1900-03-01 and
  datetimes truncate to milliseconds. Invalid dates, tables or titles raise
  `ExcelExportError`. See [Excel](development.md#excel-utility).
- `core.csv_export.to_csv(headers, rows)` returns a rewound UTF-8 `BytesIO`.
  Invalid tables and formula-like text raise `CsvExportError`. See
  [CSV](development.md#csv-utility).

Both formats accept up to 64 columns and 10,000 data rows. Select authorized
columns and rows in a stable order. Convert aware datetimes to explicit text.

### Complete Excel downloads

Use `core.excel.to_xlsx_download(headers, rows, *, basename, sheet_name="Records", row_count=None)`
when a complete report could exceed one workbook. Call it after authorizing
the export. This example uses a finite snapshot in tag order. In your app,
select the authorized rows in a consistent snapshot with a stable sort and
tie-breaker. Keep identifiers as text to preserve leading zeros.

In a [fresh project](development.md#start-in-a-named-folder), add
`authentication = true` under the existing `[features]` in `app/defaults.toml`.
Append this route to `app/routes.py`. Keep the generated imports and
blueprint. The sample generates its own records and needs no database.

```python
from core.excel import to_xlsx_download
from core.helpers import download_file

@routes.get("/reports/inventory")
@roles_required("admin")
def complete_inventory_download():
    snapshot = [(f"{i:06d}", f"Item {i}") for i in range(1, 10002)]
    result = to_xlsx_download(["Tag", "Item"], snapshot,
                              basename="inventory", sheet_name="Inventory")
    return download_file(*result)
```

Start the app, set the administrator password, sign in at `/login` and visit
`/reports/inventory`.
Open both files in the ZIP. The first ends at tag `010000` and the second
starts at `010001`. Change `10002` to `10001` and restart to try a single
workbook.

The result contains an open, rewound `BytesIO`, filename and media type.
Close the stream yourself if you skip delivery. With up to 10,000 rows,
including zero, this returns `inventory.xlsx`. Larger reports return
`inventory-excel.zip`. Here `inventory-001.xlsx` has 10,000 data rows and
`inventory-002.xlsx` has one. Each workbook repeats the headers and applies
the [same cell and sheet rules](development.md#excel-utility). Numbers use
at least three digits, widened uniformly for 1,000 or more parts.

Choose an extensionless basename matching `[A-Za-z0-9][A-Za-z0-9_-]{0,79}`.
Windows device names CON, PRN, AUX, NUL, COM1–COM9 and LPT1–LPT9 are reserved
in any letter case. By default the helper uses `len(rows)`. For a one-pass
iterator supply `row_count=len(snapshot)` alongside `rows=iter(snapshot)`.
An explicit count must be a nonnegative integer and takes precedence.
The writer checks the actual count and preserves duplicates, input order
and trailing records whose fields are all blank.

Budget memory per request for your data, one active workbook and the complete
archive with its member directory. Use only finite sources. Invalid names,
counts, mismatches and invalid worksheet data raise `ExcelExportError`.
Source, I/O and ZIP failures propagate. Handle errors in your application
and show a friendly message. Only a completed download is returned.

## Word documents

Import these functions from `core.word`. See [Word templates](word-templates.md)
for repeating rows, rich paragraphs and image authorization.

```python
from core.word import create_document, add_richtext, download_document

def inspection_download():
    report = create_document()
    report.add_heading("Inspection", level=1)
    add_richtext(report, "<p>Completed today.</p>")
    return download_document(report, "inspection.docx")
```

| Call | Result |
| --- | --- |
| `create_document()` | Fresh native python-docx document, usable outside Flask. |
| `add_richtext(document, html, *, resolve_image=None)` | Append formatted content in place. Returns `None`. Discard the document if conversion fails. |
| `richtext_to_docx(html, *, resolve_image=None)` | Deferred value for a dedicated Word paragraph marker such as `{{p findings }}`. |
| `render_docx(filename, context)` | Fill a trusted template in the active data directory's `documents/` folder. Pass a dictionary of fields. Returns an editable document. Requires an application context. |
| `download_document(document, filename)` | Serialize to a Flask attachment in a request. Supply a plain `.docx` filename. |

An image resolver takes an upload ID and returns authorized image bytes.
Catch `WordExportError` for template, conversion, filename and save failures.
Show a generic message and log details privately.

<!-- {% endraw %} -->
