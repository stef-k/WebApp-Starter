# Customize the presentation

<!-- {% raw %} -->

Dynamic pages inherit `core/templates/base.html`. The app template folder
takes precedence. Keep the existing `title` and `content` blocks. The
`navigation` block contains app links. Account controls stay separate.

[UI language](#change-the-language-of-the-shared-ui) ·
[Page layout](#a-page-with-app-links-and-styling) ·
[Forms](#a-form-with-a-shared-heading-and-actions) ·
[Inline alerts and flash messages](feedback.md) ·
[Dialogs and prompts](feedback.md#show-messages-and-collect-input) ·
[Form validation and recovery](feedback.md#correct-a-rejected-submission) ·
[Confirmation](#confirm-a-post-with-one-shared-dialog) ·
[Repeated submissions](#prevent-repeated-submissions) ·
[Instant search](#filter-a-fully-loaded-table) ·
[Error pages](#recover-when-the-error-page-breaks)

## Change the language of the shared UI

Each installation has one active language. English works with no setup.
To try Greek, open a generated project or [create one](development.md#start-in-a-named-folder).
If you have not installed dependencies yet, run the first two
[setup commands](development.md#develop-and-build-from-source) for your platform.
The build scripts use the project's `.venv` automatically.

From the project folder, copy the example translation and build the app.
If you already maintain `app/locales/el.toml`, skip the copy to keep your edits.

**Linux**

```sh
mkdir -p app/locales
cp examples/locales/el.toml app/locales/el.toml
sh build.sh
```

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Force -Path app/locales
Copy-Item examples/locales/el.toml app/locales/el.toml
.\build.ps1
```

The build above still defaults to English. Extract the archive from
`release/` into a separate folder. Start the extracted app with
`./run.sh` or `.\run.cmd` and visit `/about` to see the navigation.
The sample homepage is static and has its own language. Stop the app.
In the data folder printed at startup, edit `settings.toml`, adding the
following setting under the existing `[app]` heading or creating it once.

```toml
[app]
# Choose "en" or an exact locale packaged with this app.
locale = "el"
```

Restart the same executable and reopen `/about`. The Home link should now
read **Αρχική**. Visit a missing page to see the translated error. To make
Greek the default for new installations, set the same key in
`app/defaults.toml` before building. The usual [settings order](configuration.md)
applies. Installation settings take precedence. Switching between bundled
languages needs only a restart. Changing the translations requires rebuilding.

For the separate inventory example, create `examples/inventory/app/locales/`
and copy `examples/locales/el.toml` there before
[building inventory](development.md#an-independent-example-equipment-inventory).

### Add a language

Save a UTF-8 TOML file under `app/locales/`, outside the public assets,
templates and data directory. Each regular, non-linked file named
`<locale>.toml` declares a language. Use two or three lowercase ASCII
letters optionally followed by a hyphen and two uppercase ASCII letters.
For example, to offer Brazilian Portuguese, create `app/locales/pt-BR.toml`.

```toml
[nav]
home = "Início"

[pagination]
summary = "Página {page} de {pages}"
```

Use the exact case even on Windows. The build validates and includes every
declared file. Startup and `--check-config` validate only the selected file.
English starts with the built-in catalog and optionally applies `en.toml`.
Other locales require the exact file and apply it directly over built-in
English. A missing key inherits the English text. There is no regional,
browser or per-user language selection.

Use nonblank plain text. The starter escapes messages and inserted values in
HTML. Keep every placeholder with the same spelling and repetition count.
You can reorder them. Braces are reserved for these simple names. Format
specifiers, conversions and expressions are invalid. If validation fails,
check the reported file and key against the English catalog and run
`--check-config` again before starting.

### Supported keys

The [English catalog](https://github.com/stef-k/WebApp-Starter/blob/main/core/english.toml)
lists every key, English default and required placeholder. Use the
`core/english.toml` in your source version as the reference. Each table
defines a component. For example, `home` in `[nav]` becomes
`starter_text("nav.home")` in Python or Jinja. See the [helper reference](helpers.md#starter-messages).

| Table | Keys |
| --- | --- |
| `[nav]` | `skip`, `main`, `toggle`, `home`, `theme`, `auto`, `light`, `dark` |
| `[auth]` | `login`, `logout`, `account_login`, `admin_login`, `username`, `password`, `change_password`, `change_help`, `current_password`, `new_password`, `password_help`, `repeat_password`, `invalid_password`, `invalid_credentials`, `throttled`, `disabled`, `csrf` |
| `[form]` | `save`, `saving`, `cancel`, `edit`, `delete` |
| `[confirm]` | `title`, `accept`, `cancel`, `close`, `unavailable` |
| `[role]` | `admin`, `editor`, `viewer` |
| `[accounts]` | `manage`, `create`, `edit`, `delete`, `delete_heading`, `delete_help`, `reset`, `reset_heading`, `reset_help`, `role_help`, `region`, `display_name`, `display_help`, `role`, `scopes`, `scopes_help`, `none`, `notes`, `notes_help`, `last_login`, `no_login`, `status`, `enabled`, `disabled`, `sessions`, `actions`, `created`, `updated`, `deleted`, `password_reset` |
| `[validation]` | `username`, `password`, `display_name`, `notes_text`, `notes_length`, `scopes`, `unknown_scope`, `admin`, `role`, `duplicate`, `conflict`, `last_admin`, `status`, `current_password`, `mismatch` |
| `[pagination]` | `label`, `summary`, `page`, `first`, `previous`, `next`, `last` |
| `[error]` | `status`, `reference`, `home`, `title`, `message`, `warning`, `title_400`, `message_400`, `title_401`, `message_401`, `title_403`, `message_403`, `title_404`, `message_404`, `title_405`, `message_405`, `title_409`, `message_409`, `title_413`, `message_413`, `title_429`, `message_429`, `title_500`, `message_500`, `title_503`, `message_503` |

The starter covers shared navigation, accessible labels, themes, sign-in,
account management, standard form actions, pagination and HTTP errors.
For other HTTP statuses, translated locales use generic error guidance.
Application-specific descriptions remain in your control. Status 500 always
uses a safe explanation. Stored roles and values, scope labels, dates, number
formats, static HTML, sample content, application notifications, the rich
editor and command-line messages stay unchanged.

## A page with app links and styling

The starter’s About page uses `super()` to retain Home. Add the page's own
styles in the `styles` block after the shared styles. For example, on a
Reports page whose registered endpoint is `application.reports`:

```jinja
{% extends "base.html" %}
{% block title %}Reports{% endblock %}
{% block navigation %}
  {{ super() }}
  <a class="nav-link active" aria-current="page"
     href="{{ url_for('application.reports') }}">Reports</a>
{% endblock %}
{% block styles %}
  <link rel="stylesheet" href="/reports.css">
{% endblock %}
{% block content %}
  <h1>Reports</h1>
  <div class="table-responsive" tabindex="0" role="region" aria-label="Reports">
    <table class="table align-middle">
      <thead><tr><th>Report</th><th>Owner</th></tr></thead>
      <tbody>
        {% for report in reports %}
          <tr><th scope="row">{{ report.name }}</th><td>{{ report.owner }}</td></tr>
        {% else %}
          <tr><td colspan="2">No reports.</td></tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
{% endblock %}
```

Place `reports.css` under `app/static/`. Keep authorization and the data
query in the handler. See the `examples/inventory/app/templates/inventory_list.html`
for filters and paging. To share navigation across app templates, extend
`base.html` in an app layout such as `reports_layout.html` and make those
pages extend that file. Use `request.endpoint` to mark the current link.

## A form with a shared heading and actions

For a protected POST endpoint with authentication enabled, follow
`examples/inventory/app/templates/inventory_form.html`.
Supply `error` and the editable values from the handler. The form posts back
to its own URL and includes the CSRF field. Keep validation on the server.

```jinja
{% extends "starter_form.html" %}
{% set cancel = "/" %}
{% block title %}Edit report{% endblock %}
{% block fields %}
  <label>Report name
    <input class="form-control" name="name" value="{{ report.name }}" required>
  </label>
{% endblock %}
```

Use `flash("Report saved.", "success")` before redirecting when sessions are
enabled. Uncategorised messages use the info alert. Other supported categories
are `info`, `warning` and `error`. Set `submit` for custom button text and
`destructive = true` only for destructive confirmations.

## Confirm a POST with one shared dialog

Include `{% include "components/confirm.html" %}` once, outside the forms.
It uses the layout's local Bootstrap CSS and bundle, and loads
`/_starter/confirm.js`. Each action needs its own POST form and a disabled
button with a nonblank `data-starter-confirm` description. Keep the
attribute quoted and let Jinja escape the value. The dialog displays text.

| Button | Form requirements | Confirmed submission |
| --- | --- | --- |
| `type="button"` | Only hidden fields and this trigger. Nest it or use `form="form-id"`. | Hidden fields only. |
| `type="submit"` | This button is the only submitter. Editable controls are allowed. | Native validation and the original submitter, including its name and value. |

Use `data-confirm-title`, `data-confirm-accept` and `data-confirm-cancel` to
override **Confirm action**, **Confirm** and **Cancel**. The language
catalog supplies the defaults. Include `data-confirm-danger` for red
destructive styling. Omit it for a primary action.

### Try both modes offline

In a fresh generated project with a new data directory, set
`authentication = true` and `database = true` under the existing
`[features]` in `app/defaults.toml`. Keep password mode. Save this as
`app/migrations/0002_samples.sql` to seed two disposable items.

```sql
INSERT INTO items (id, name) VALUES (1, 'Desk'), (2, 'Printer');
```

Append to the generated `app/routes.py`, keeping its original imports.

```python
from flask import abort, redirect, request
from core.database import get_database

@routes.get("/samples")
@roles_required("admin")
def samples():
    with get_database().read() as conn:
        rows = conn.execute("SELECT id, name FROM items ORDER BY id").fetchall()
    return render_template("samples.html", rows=rows)

@routes.post("/samples/<int:item_id>/delete")
@roles_required("admin")
def delete_sample(item_id):
    if item_id == 2 and (request.form.get("action") != "delete"
                         or not request.form.get("reason", "").strip()):
        abort(400)
    with get_database().write() as conn:
        result = conn.execute("DELETE FROM items WHERE id = ? AND name = ?",
                              (item_id, request.form["original_name"]))
        if result.rowcount != 1:
            abort(409)
    return redirect("/samples", code=303)
```

Save this as `app/templates/samples.html`. The two demo IDs illustrate
different workflows. A real application would choose the controls and
server checks according to its business rules.

```jinja
{% extends "base.html" %}
{% block content %}
  <h1>Sample items</h1>
  {% include "components/confirm.html" %}
  {% for row in rows %}
    <form method="post" id="delete-{{ row.id }}" class="mt-3" data-starter-submit-once
          action="{{ url_for('application.delete_sample', item_id=row.id) }}">
      <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
      <input type="hidden" name="original_name" value="{{ row.name }}">
      {% if row.id == 2 %}
        <label>Reason <input class="form-control" required name="reason"></label>
        <button type="submit" class="btn btn-danger" disabled name="action" value="delete"
                data-starter-confirm="Delete {{ row.name }}?" data-confirm-danger>
          Delete {{ row.name }}
        </button>
      {% endif %}
    </form>
    {% if row.id != 2 %}
      <button type="button" class="btn btn-danger" disabled form="delete-{{ row.id }}"
              data-starter-confirm="Delete {{ row.name }}?" data-confirm-title="Remove item"
              data-confirm-accept="Delete" data-confirm-cancel="Keep" data-confirm-danger>
        Delete {{ row.name }}
      </button>
    {% endif %}
  {% else %}
    <p>No items left.</p>
  {% endfor %}
{% endblock %}
```

Start the app, set the administrator password, sign in and open `/samples`.
Choose **Delete Desk** and press Escape. Focus returns to the button.
Try **Delete Printer** without a reason, then enter a reason and press
Enter. The dialog focuses **Cancel**. Tab to **Confirm** and press Enter.
Only Desk should remain after a reload. To test a package, stop the server
and run `sh build.sh` on Linux or `.\build.ps1` in Windows PowerShell from
the project folder. Extract the archive from `release/` and run the
executable with a fresh `--data-dir`. The dialog works offline.

### Failure and recovery

Missing JavaScript or Bootstrap leaves the buttons disabled and a reload
notice visible. Once loaded, `confirm.js` also blocks native submit events
if Bootstrap fails to initialize. If `confirm.js` itself is unavailable,
disabled buttons still prevent ordinary use, but no listener can intercept
`requestSubmit()`. Keep application scripts from submitting these forms
independently.

A changed target or payload during confirmation stops the
action. Reload and verify the current record before proceeding. Keep server
authorization, CSRF, input checks and conflict handling in the route.
Returning with **Back** discards the previous selection. If your application
keeps the dialog open by cancelling dismissal, choose **Cancel** and select
the action again. The old selection can no longer be confirmed.

Use the inventory example's separate server confirmation page if the
action must also work without JavaScript.

Use initially rendered forms and normal browser submissions. This helper
does not cover direct `form.submit()`, DOM replacement or background requests.

## Prevent repeated submissions

Add `data-starter-submit-once` to an ordinary POST form that navigates in
the current window. For `starter_form.html`, set `submit_once = true`.
The shared layout loads the local module. In a custom layout include it once.

```jinja
<script type="module" src="/_starter/submit-once.js"
        data-pending-label="{{ starter_text('form.saving') }}"></script>
```

The first valid submission marks that form busy and shows a live **Saving…**
status. Use `data-pending-label="Deleting…"` on the form to override the
translated default. Further clicks and Enter submissions on that form are
blocked while it is pending. Buttons, files, rich text and hidden values
remain in the browser's normal submission. Validation failure, cancelling the
dialog or a listener calling `preventDefault()` synchronously leaves the
form available. For asynchronous validation, cancel the submit event before
the first `await`. Once the browser accepts a POST, a delayed call to
`preventDefault()` cannot cancel the request or release the guard.
The [two deletion forms](#try-both-modes-offline) above reserve the action
only after confirmation. Other forms remain independent.

### Try a create operation offline

Use the same generated project and settings as the sample items above.
Append this route to `app/routes.py`. It uses the imports from that example.
The create form works independently of the confirmation component.

```python
@routes.route("/samples/new", methods=["GET", "POST"])
@roles_required("admin")
def new_sample():
    if request.method == "GET":
        return render_template("new_sample.html")
    name = request.form.get("name", "").strip()
    if not name:
        return render_template("new_sample.html", error="Enter a name."), 400
    with get_database().write() as conn:
        conn.execute("INSERT INTO items (name) VALUES (?)", (name,))
    return redirect("/samples", code=303)
```

Save this as `app/templates/new_sample.html`.

```jinja
{% extends "starter_form.html" %}
{% set submit_once = true %}
{% set cancel = "/samples" %}
{% block title %}Add sample{% endblock %}
{% block fields %}
  <label>Name <input required class="form-control" name="name"></label>
{% endblock %}
```

Restart, sign in and open `/samples/new`. Submit spaces, then correct the
name. With browser network throttling enabled, double-click **Save** or
press Enter repeatedly. Check that the list shows one new row. Open
`/samples/new` again for another entry. Going Back after a validation
error can prompt you to repeat the rejected POST. Rebuild before testing
the extracted package.

### Recovery and limits

If a save stalls, stops or loses its connection, check the saved result in
another tab. Open a fresh GET of the form before trying again if necessary.
Avoid reloading a POST. The guard never retries or guesses whether the server
committed a write. Browser history restoration clears its pending state.

The guard follows the submit button's `formtarget` override or the form's
`target`, falling back to the page's base target when empty. It covers the
current window or frame, including `_self` and an exact match for its name.
On a top-level page, `_parent` and `_top` also stay in the current window.
Inside an iframe they navigate another context and skip the guard, as does
`_blank` anywhere.

With JavaScript off, ordinary forms submit normally. The separate confirmation
component keeps its triggers disabled. Omit the guard for downloads, other
windows, background requests and responses that leave the same page open.
Direct `form.submit()` skips the submit event. Handle duplicates from other
tabs, clients and network retries on the server when needed.

## Filter a fully loaded table

For a small directory, let the browser filter all authorized records
offline. To try it in a new project, replace `app/templates/about.html`
with this example and visit `/about`. Type `angelos`, `sales` or `200`,
then press Escape to clear the filter. The short spelling rule below
covers this example's name only. Supply your own rules for your data.

```jinja
{% extends "base.html" %}
{% block content %}
  <h1>Directory</h1>
  <label for="directory-query" class="form-label">Name or extension</label>
  <input id="directory-query" type="text" class="form-control mb-3"
         aria-controls="directory" disabled>
  <p id="unavailable" role="status">Filtering unavailable. Reload or browse all entries.</p>
  <div class="table-responsive">
    <table id="directory" class="table">
      <thead><tr><th>Name</th><th>Extension</th></tr></thead>
      <tbody>
        {% for name, extension in [('Άγγελος', '201'), ('Sales', '200')] %}
          <tr data-search-row>
            <td data-search-cell>{{ name }}</td>
            <td data-search-cell>{{ extension }}</td>
          </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
  <script type="module">
    import {bindTableSearch} from '/_starter/table-search.js';

    const letters = {'ά':'a', 'γγ':'ng', 'ε':'e', 'λ':'l', 'ο':'o', 'ς':'s'};
    const directory = bindTableSearch(
      document.querySelector('#directory-query'),
      document.querySelector('#directory'),
      document.querySelector('#unavailable'),
      {normalize: text => text.toLowerCase().replace(/γγ|[άελος]/gu, key => letters[key])}
    );
  </script>
{% endblock %}
```

Call `bindTableSearch(input, container, notice, options = {})` once for
each independent list. Keep the labelled text input outside forms.
Start with a visible notice and disabled input so blocked scripts leave all
rows readable. Use separate, non-nested records marked `data-search-row`
on table rows or Bootstrap grid columns. The helper manages their
visibility. Mark only plain text descendants with `data-search-cell`.
Their `textContent` is searchable, including any visually hidden text.
Keep actions, IDs and other unwanted content outside marked cells.

Omit the fourth argument for ordinary lowercase matching. An optional
`normalize` must synchronously return a string for each cell and the
trimmed query. A literal substring must occur within one cell. An empty
normalized query shows all rows in their original order. No matches
leaves the headings visible. Filtering runs immediately on input and
again after history restoration. It makes no requests or changes to
exports. After adding, removing or editing rows, call `directory.refresh()`
in the same module to rebuild the cached cell values and apply the current
query. A failed normalizer restores all rows, disables the input and shows
the notice. Fix the cause and call `refresh()` to resume filtering.

Escape clears and focuses the search for the focused list. With one list
it also works elsewhere on the page. Other editable controls, native modal
dialogs, Bootstrap dialogs, offcanvas drawers and dropdowns keep their keys.
For example, close a filter drawer with Escape and the visible rows stay
the same. Press Escape in the search box to clear the filter.

Only send records that this visitor may read. For data spread
across server pages, [filter on the server before pagination](helpers.md#paginate-a-filtered-list).

## Replace the layout

Supply `app/templates/base.html` with your own HTML, title and content
blocks. The core injects no styles or scripts into it. Provide navigation,
messages and the appropriate account controls, including the logout POST
with CSRF. You can override individual built-in templates by filename too.
Provide a separate app page for a custom HTML error or register a Flask
error handler. Existing handlers, custom responses and downloads take precedence.

The static demo at `app/static/index.html` is plain HTML. It declares its
own links and theme control and cannot display session-specific actions.
Keep its `data-app` equal to `app.id` when cloning the demo. Pages share a
`theme:<app.id>` browser storage entry on the same origin. Auto follows
system changes. Blocked storage leaves a working per-page selector.

Reserve the `starter_ui` endpoint and these public files under
`/_starter/`. The base layout loads Bootstrap CSS and JavaScript,
`starter.css`, `theme.js`, `submit-once.js` and `editor-loader.js` even on the login page.
The editor loads `editor.js`, `editor-images.js` and `tiptap.min.js`
when an eligible field appears. The confirmation component loads `confirm.js`.
Pages that opt into table filtering import `table-search.js`.
The two Bootstrap filenames are
`bootstrap.min.css` and `bootstrap.bundle.min.js`.

Application static files still require login on private sites.
Keep styles needed before authentication in the login template or the
bundled presentation resources.

## Recover when the error page breaks

The default HTML error page uses `starter_error.html` and your layout. If
rendering fails, visitors still receive the original HTTP status and a
standalone page with a home link. It uses the selected messages from memory
and falls back to English if lookup fails. It needs no templates, scripts or
database. When [diagnostics](diagnostics.md) are active, the page shows a
reference if the report was delivered. Look up the original unexpected
failure first. For an ordinary HTTP error such as a missing page, look for
an `error_page` event during `render`.

### Try the fallback page

In a disposable generated project, create `app/templates/starter_error.html`
with just the line below. It asks Jinja for a file that does not exist.

```jinja
{% include "missing-example-layout.html" %}
```

Start the app and visit `/missing-example-page`. Expect HTTP 404, a plain
page and a link home. With the generated logging defaults, use the displayed
[reference to find the event](diagnostics.md#find-an-error-by-reference).
Stop the app, remove the test override and restart. The same address now
shows the usual styled 404 page.

### Supply your own response

For translated or operation-specific recovery, register a handler in
your app's `register(app)` function. For example, a Greek order entry app
can override the default 503 page without relying on the shared layout.

```python
from flask import request


def register(app):
    @app.errorhandler(503)
    def unavailable(error):
        response = error.get_response(request.environ)  # Keep Retry-After.
        advice = ""
        if request.method == "POST" and request.endpoint == "orders.create":
            advice = "<p>Ελέγξτε τις παραγγελίες σας πριν υποβάλετε ξανά τη φόρμα.</p>"
        response.set_data(
            '<!doctype html><html lang="el"><meta charset="utf-8">'
            '<title>503</title><h1>Η υπηρεσία δεν είναι διαθέσιμη.</h1>'
            f'{advice}<a href="/">Αρχική σελίδα</a></html>'
        )
        response.headers["Cache-Control"] = "no-store"
        return response
```

Use your actual endpoint name. The example uses fixed text and asks the
customer to check their orders before submitting again. Your application
owns commit, rollback and retry decisions. The starter never repeats a
write and cannot determine whether a change was saved. If you supply a
custom handler, it must handle its own rendering failures.

<!-- {% endraw %} -->
