# Worked examples

<!-- {% raw %} -->

Each exercise starts with a fresh project or a fresh copy of inventory.
Use test records and a separate data folder for each app. Stop one server
before starting another on the same port. Everything runs on loopback.

Start with the [static website](#from-source-to-a-static-website),
[one administrator](#one-administrator-and-read-only-visitors),
[named roles](#named-roles) or [assigned offices](#limit-editors-to-assigned-offices).
If you already have an app, jump to [forms and lists](#forms-and-lists)
or [reports and operations](#add-features-to-a-business-app).

## From source to a static website

Create a project with Python 3.12 from the original starter source.
On Linux use `python3` in place of `python` if needed.

```sh
python create.py ../OfficeHours
cd ../OfficeHours
```

Replace `app/static/index.html` with the following file. Leave authentication
and the database off. The included CSS works without an internet connection.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Office hours</title>
  <link rel="stylesheet" href="/_starter/bootstrap.min.css">
</head>
<body class="container py-5">
  <h1>Office hours</h1>
  <p>Monday to Friday, 09:00–16:00</p>
  <a href="mailto:office@example.org">Contact the office</a>
</body>
</html>
```

For a static-only site, replace `app/__init__.py` with this registration hook.
This leaves the demo routes unregistered. Keep private files out of the
static directory. The starter can serve its contents at both `/file` and
`/static/file`.

```python
def register(app):
    """Serve the static folder without registering application routes."""
```

Install build dependencies once and start the source app. Stop it with
Ctrl+C before the build step. Run these commands from the new folder.

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-build.txt
sh run.sh
sh build.sh
mkdir ../hours-package
tar -xzf release/officehours-*.tar.gz -C ../hours-package
../hours-package/run.sh --data-dir "$HOME/office-hours-test"
```

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\run.cmd
.\build.ps1
Expand-Archive -Path .\release\officehours-*.zip -DestinationPath ..\hours-package
..\hours-package\run.cmd --data-dir "$HOME\office-hours-test"
```

In both runs open the printed URL. Expect **Office hours** at `/` and
a 404 at `/about`. Deliver the whole archive. The receiving host only needs
to extract it and start the launcher. For a dynamic home page, try the
[Flask route example](development.md#create-your-own-application) in a fresh project.
For other platforms see [building native releases](development.md#optional-releases-for-generated-projects).

## One administrator and read-only visitors

Use the [inventory package](development.md#an-independent-example-equipment-inventory).
Make an empty data folder outside the program and save this as its
`settings.toml`. Inventory already enables the database and authentication.

```toml
[authentication]
# Use "password" for a single administrator or "accounts" for named users.
mode = "password"
# false allows visitors to browse. true requires a login to read.
require_login = false
```

Launch the extracted package with `./run.sh --data-dir "$HOME/inventory-demo"`
or `.\run.cmd --data-dir "$HOME\inventory-demo"`, substituting your folder.
Choose the administrator password in the terminal. Open the printed address.

1. Log in and add tag `00123`, name `Desk`, location `North`. Change its status.
2. Open a private window. Search for `Desk` and sort the list. The record is
   visible, but there are no edit, delete or export controls. Opening
   `/items/new` requires a login.
3. Back in the first window, export the matching list as Excel and CSV.
   Compare the identifier in Excel with the raw CSV text. Delete the record
   and refresh the visitor's list.

Use anonymous browsing only for data every visitor may read. For **named
read-only users**, use the next exercise with one Admin and only Viewers.

## Named roles

Start inventory against a new data folder. Use this `settings.toml`.

```toml
[authentication]
# "accounts" enables individual usernames. "password" shares one administrator.
mode = "accounts"
# true keeps the catalog private. false permits anonymous reading.
require_login = true
# true records the latest successful sign-in. false stops recording.
track_last_login = true
```

Set the first password locally, sign in as `admin` and choose **Manage
accounts**. Create a Viewer and an Editor with distinct usernames. Give
the Viewer a display name and an administrator note. Try each account in
a separate browser session.

| Inventory action | Viewer | Editor | Admin |
| --- | --- | --- | --- |
| Read, search and sort | Yes | Yes | Yes |
| Create, edit and export | No | Yes | Yes |
| Delete or manage users | No | No | Yes |

Try editing one record in two tabs. Save one and then the other. The stale
save should report a conflict. Check the last sign-in time as Admin.
Only administrators can see the note in the account editor. Disable the
Viewer and refresh its session. See [account management](running.md#named-accounts-and-lightweight-rbac)
for password changes, local resets and reverting the tracking option.

## Limit editors to assigned offices

This separate **office register** gives Editors full CRUD within assigned
offices. Viewers can read assigned offices. Admins can manage both. The
inventory example above has a different delete policy.

From the original starter folder, run `python3 create.py ../OfficeRegister`
on Linux or `python create.py ../OfficeRegister` on Windows. Enter the project
with `cd ../OfficeRegister` and follow the first two
[setup commands](development.md#develop-and-build-from-source) for your platform.

In `app/defaults.toml`, paste the following block immediately after
`logging = true` in the existing `[features]` table. Keep that line and
the table heading. The first two keys enable the required services.
The remaining tables set up named accounts and define two office scopes.
Choose stable scope keys for your own application.

```toml
# Both services must be true for this register.
database = true
# true enables sign-in. This app rejects false.
authentication = true

[authentication]
# This app requires "accounts" for individual assignments.
mode = "accounts"
# Keep true to require a login on all business pages.
require_login = true

[app.scopes]
# Nonblank display label. The stored key remains north.
north = "North office"
# Translate the label without changing the south key.
south = "Νότιο γραφείο"
```

Add `app/migrations/0002_offices.sql`. Keep the initial migration unchanged.
The new table uses permanent record IDs and a revision to detect stale edits.

```sql
CREATE TABLE desks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    office TEXT NOT NULL CHECK(office IN ('north', 'south')),
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 100),
    revision INTEGER NOT NULL DEFAULT 1
);
```

Replace `app/__init__.py` with the following code.

```python
from core.config import ConfigError
from .routes import routes

def register(app):
    cfg = app.config["STARTER_SETTINGS"]
    if not (cfg["features"]["database"] and cfg["features"]["authentication"]
            and cfg["authentication"]["mode"] == "accounts"
            and cfg["authentication"]["require_login"]):
        raise ConfigError("The office register requires SQLite and private named accounts.")
    app.register_blueprint(routes)
```

Replace `app/routes.py`. Each office has a separate URL. The query checks
the office even when the submitted ID belongs to another office.

```python
from flask import Blueprint, abort, redirect, render_template, request, url_for
from core.helpers import get_settings
from core.database import get_database
from core.security import has_scope, roles_required

routes = Blueprint("offices", __name__)

def offices():
    labels = get_settings()["app"]["scopes"]
    return {k: labels[k] for k in ("north", "south") if has_scope(k)}

@routes.get("/")
@routes.get("/office/<office>")
@roles_required("admin", "editor", "viewer")
def index(office=None):
    labels = offices()
    if office is not None and office not in labels:
        abort(403)
    with get_database().read() as db:
        rows = db.execute("SELECT * FROM desks WHERE office=? ORDER BY id", (office,)).fetchall()
    return render_template("desks.html", offices=labels, office=office, rows=rows)

@routes.post("/office/<office>")
@roles_required("admin", "editor")
def save(office):
    if office not in offices():
        abort(403)
    action = request.form["action"]
    name = request.form.get("name", "").strip()
    if action != "delete" and not 1 <= len(name) <= 100:
        abort(400)
    with get_database().write() as db:
        if action == "add":
            db.execute("INSERT INTO desks(office,name) VALUES (?,?)", (office, name))
        else:
            match = (office, request.form["id"], request.form["revision"])
            if action == "edit":
                result = db.execute(
                    "UPDATE desks SET name=?, revision=revision+1 WHERE office=? AND id=? AND revision=?",
                    (name, *match))
            elif action == "delete":
                result = db.execute("DELETE FROM desks WHERE office=? AND id=? AND revision=?", match)
            else:
                abort(400)
            if result.rowcount != 1:
                abort(409)
    return redirect(url_for("offices.index", office=office))
```

Save this as `app/templates/desks.html`. The shared layout supplies login,
logout, account management and theme selection.

```jinja
{% extends "base.html" %}
{% block content %}
  <h1>Office register</h1>
  {% for key, label in offices.items() %}
    <a class="btn btn-outline-primary" href="{{ url_for('offices.index', office=key) }}">{{ label }}</a>
  {% else %}
    <p>Ask an administrator for office access.</p>
  {% endfor %}
  {% if office %}
    <h2 class="mt-4">{{ offices[office] }}</h2>
    {% set writer = has_role('admin', 'editor') %}
    {% for row in rows %}
      {% if writer %}
        <form method="post" class="my-2">
          <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
          <input type="hidden" name="id" value="{{ row.id }}">
          <input type="hidden" name="revision" value="{{ row.revision }}">
          <label>Desk {{ row.id }} <input name="name" maxlength="100" value="{{ row.name }}" required></label>
          <button name="action" value="edit">Save</button>
          <button name="action" value="delete" formnovalidate>Delete</button>
        </form>
      {% else %}
        <p>{{ row.name }}</p>
      {% endif %}
    {% endfor %}
    {% if writer %}
      <form method="post">
        <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
        <label>New desk <input name="name" maxlength="100" required></label>
        <button name="action" value="add">Add</button>
      </form>
    {% endif %}
  {% endif %}
{% endblock %}
```

Run `./run.sh` or `.\run.cmd`. Sign in as Admin, add a desk in each office
and assign only North to an Editor and a Viewer. The Editor can add, rename
and delete a North desk. The Viewer sees names without forms. Both should
get a 403 at `/office/south`. Remove the Editor's assignment and sign in
again. No office should appear. For moving records between offices see
[checking both offices in a transaction](access.md#optional-access-scopes).

## Forms and lists

Try these exercises in a generated project. Each link gives the files to
edit and the settings to use. The create form builds on the deletion
example, so keep that project for both steps.

| Try it | Check the result |
| --- | --- |
| [Bundle a Greek translation](presentation.md#change-the-language-of-the-shared-ui) | Switch languages after building. Open `/about` and a missing page to see the translated navigation and error. |
| [Search a directory](presentation.md#filter-a-fully-loaded-table) | Type `angelos` to find Άγγελος. Press Escape to restore the full list. |
| [Show a flash message](feedback.md#show-a-result-after-redirect) | Choose **Simulate save**. Check that **Saved.** appears once and disappears on refresh. |
| [Collect input in a dialog](feedback.md#show-messages-and-collect-input) | Type a note, cancel and reopen the prompt. Your text should still be there. |
| [Recover from a validation error](feedback.md#correct-a-rejected-submission) | Save a 41-character note. The dialog reopens with the error and your text. Shorten it and save again. |
| [Confirm a deletion](presentation.md#try-both-modes-offline) | Cancel one deletion, then confirm a different row with a required reason. |
| [Prevent a duplicate save](presentation.md#try-a-create-operation-offline) | Submit a new item twice while the first save is pending. Check that the list gains one row. |
| [Edit in two tabs](development.md#detect-stale-edits-and-deletes) | Save in one tab. The other tab keeps your draft and reports a conflict. |
| [Download 10,001 records](helpers.md#complete-excel-downloads) | Open two numbered workbooks in one ZIP. Reduce the count to 10,000 for a single XLSX. |

## Add features to a business app

Use a fresh inventory copy for each extension unless combining them
deliberately. If two guides use migration 0002, assign the next unused
number to the second migration. Keep the existing sequence intact.

| Task | Example and result |
| --- | --- |
| Brand a page | [Layout and navigation](presentation.md) with local assets, mobile menu and browser theme |
| Record a change | [Audit history](audit-history.md) committed with the business record |
| Upload a private attachment | [Attach and download files](uploads.md#try-it-in-the-inventory-example), then [share or retire files](uploads.md#share-one-file-between-two-records) |
| Write formatted notes | [Preview rich text](richtext.md#opt-in-to-offline-editing) and [save local pictures](richtext.md#add-images-to-an-equipment-report) |
| Create reports | [Word from code](development.md#word-documents), [repeating table template](word-templates.md) and [formatted report with pictures](word-templates.md#formatted-reports-and-photographs) |
| Export search results | [Excel](development.md#excel-utility) and [CSV](development.md#csv-utility) with limits and error handling |
| Investigate an error | [Trace a rejected export](diagnostics.md#trace-a-rejected-export) from the displayed reference to its private log entry |
| Set up the first database | [Check the path and approve creation](running.md#confirm-database-creation) before the first unattended start |
| Run unattended | [Desktop and unattended flags](running.md#choose-whether-to-open-a-browser), [Task Scheduler or systemd](deployment.md), [HTTPS](https.md), [startup logs](diagnostics.md#keep-two-bounded-startup-transcripts) |
| Recover a deployment | [Schedule backups and restore a test copy](backups.md), then [upgrade](running.md#upgrade-without-moving-data) |

<!-- {% endraw %} -->
