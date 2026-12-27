# Feedback for users

<!-- {% raw %} -->

Use an inline alert to explain the current page. After a successful POST,
use Flask's `flash` and redirect to show the result once. Both options
use Bootstrap from the local package. Include the outcome in words so
the message makes sense without color.

## Show an inline alert without sessions

[Create a project](development.md#start-in-a-named-folder) and run the first
two [setup commands](development.md#develop-and-build-from-source) for your
platform. Leave authentication disabled. Append this route to `app/routes.py`
using the existing blueprint and `render_template` import.

```python
@routes.get("/notice")
def notice():
    return render_template("notice.html", message="Demo mode. Changes are temporary.")
```

Save this as `app/templates/notice.html`.

```jinja
{% extends "base.html" %}
{% import "components/feedback.html" as feedback with context %}
{% block content %}
  <h1>Preview</h1>
  {{ feedback.alert(message, "warning", dismissible=true) }}
{% endblock %}
```

Run `sh run.sh --data-dir "$HOME/notice-demo"` on Linux or
`.\run.cmd --data-dir "$HOME\notice-demo"` on Windows with a fresh folder.
Visit `/notice` on the printed server. Close the warning with the keyboard.
Refresh to show it again. Stop the server with Ctrl+C.

## Show a result after redirect

In a new folder named `feedback-demo` under your home directory, create
`settings.toml` with these lines.

```toml
[features]
# true enables login and sessions. false disables both.
authentication = true
```

Append both routes to `app/routes.py`. The generated file already imports
`roles_required`. This exercise simulates a save. In an app, validate the
input and commit the change before reporting success.

```python
from flask import flash, redirect, url_for

@routes.get("/feedback")
@roles_required("admin")
def feedback_demo():
    return render_template("feedback.html")

@routes.post("/feedback")
@roles_required("admin")
def simulate_save():
    flash("Saved.", "success")
    return redirect(url_for("application.feedback_demo"), code=303)
```

Create `app/templates/feedback.html`. Set the options at the top level
because the layout renders flashes before the content block.

```jinja
{% extends "base.html" %}
{% set starter_flash_dismissible = true %}
{% set starter_flash_auto_dismiss = true %}
{% block content %}
  <h1>Try a success message</h1>
  <form method="post" data-starter-submit-once>
    <input type="hidden" name="_csrf" value="{{ csrf_token() }}">
    <button class="btn btn-primary" type="submit">Simulate save</button>
  </form>
{% endblock %}
```

Start with `sh run.sh --data-dir "$HOME/feedback-demo"` on Linux or
`.\run.cmd --data-dir "$HOME\feedback-demo"` on Windows. Set the administrator
password at the terminal, log in and visit `/feedback`. Choose **Simulate save**.
Look for **Saved.** above the heading. Refreshing shows no second message
and sends no second POST.

Use brief, nonsensitive text. Flashes share the session cookie and large
messages can exceed its capacity. Redirect to a page that renders them.
A static HTML file does not run Jinja.

## Choose a category and dismissal behavior

`feedback.alert(message, category="info", dismissible=false, auto_dismiss=false)`
accepts plain text. Both APIs display HTML as text, even when marked safe.
Use `info`, `success`, `warning` or `error`. Errors use Bootstrap danger and
the alert role. Other messages use the status role. Unknown categories and
uncategorized flashes use the info style.

By default messages stay until you leave the page. Enable either option
on individual inline alerts or for all flashes on a page.

| Inline option | Flash setting | Effect |
| --- | --- | --- |
| `dismissible=true` | `starter_flash_dismissible` | Adds a localized Close button. Focus returns to the main area or enclosing dialog after keyboard dismissal. |
| `auto_dismiss=true` | `starter_flash_auto_dismiss` | Adds Close and a ten-second timer for info and success. For flashes, specify the category explicitly. |

Keep essential feedback visible. Use timers only for nonessential messages
whose information is available elsewhere. Pointing at the alert, focusing
it or hiding the tab cancels its timer for the rest of that page visit.

With scripts disabled or Bootstrap unavailable, the text stays
visible. If you [replace the layout](presentation.md#replace-the-layout),
copy the flash loop, main landmark and local Bootstrap assets from
`core/templates/base.html`. Include `/_starter/feedback.js` as a module
after the bundle for dismissal.

## Show messages and collect input

Use a message for help, a prompt for one field, or a form dialog for
several. If the user only needs to approve a submitted form, use the
[shared confirmation](presentation.md#confirm-a-post-with-one-shared-dialog).

In a [generated project](development.md#start-in-a-named-folder), use
the [authentication setup above](#show-a-result-after-redirect).
Append this example to `app/routes.py`. The generated file already imports
`render_template` and `roles_required`. These routes validate input without
saving anything. Keep permission checks and validation in your own routes.

```python
from flask import abort, flash, redirect, request, url_for

@routes.get("/dialogs")
@roles_required("admin")
def dialogs_demo():
    return render_template("dialogs.html", values={}, errors={})

@routes.post("/dialogs/<operation>")
@roles_required("admin")
def submit_dialog(operation):
    fields = {
        "rename": ("name",),
        "note": ("note",),
        "priority": ("priority",),
        "contact": ("code", "city"),
    }
    if operation not in fields:
        abort(404)
    values = {}
    for field in fields[operation]:
        submitted = request.form.getlist(field)
        if len(submitted) != 1:
            abort(400)
        values[field] = submitted[0]

    error = None
    if operation == "priority":
        if values["priority"] not in ("low", "high"):
            error = "Choose Low or High."
    elif any(not text.strip() or len(text) > 40 for text in values.values()):
        error = "Fill in each field using up to 40 characters, including spaces."
    if error:
        return render_template("dialogs.html", values=values,
                               errors={operation: error}), 422

    flash("Input accepted.", "success")
    return redirect(url_for("application.dialogs_demo"), code=303)
```

Create `app/templates/dialogs.html`. Use a unique ID starting with a
letter and containing only ASCII letters, digits, underscores and hyphens.
Reserve that ID and its hyphenated prefix for each instance. Keep the
calls outside forms, overlays and fixed containers.

```jinja
{% extends "base.html" %}
{% import "components/dialogs.html" as ui with context %}
{% block content %}
  <h1>Try the dialogs</h1>
  {{ ui.message("help", "Help", "About this demo", "No changes are saved.") }}

  {% set endpoint = "application.submit_dialog" %}
  {{ ui.prompt("rename", "Rename", "Rename department",
               url_for(endpoint, operation="rename"), "name", "Name",
               value=values.get("name", "Sales"), required=true,
               submit="Rename", error=errors.get("rename")) }}
  {{ ui.prompt("note", "Add note", "Add a note",
               url_for(endpoint, operation="note"), "note", "Note",
               kind="textarea", required=true,
               value=values.get("note", ""), error=errors.get("note")) }}
  {{ ui.prompt("priority", "Set priority", "Choose priority",
               url_for(endpoint, operation="priority"), "priority", "Priority",
               kind="select", required=true,
               value=values.get("priority", ""), error=errors.get("priority"),
               choices=[("low", "Low"), ("high", "High"), ("", "Choose")]) }}

  {% call ui.form_dialog("contact", "Edit contact", "Edit contact",
                         url_for(endpoint, operation="contact"),
                         error=errors.get("contact")) %}
    <label>Code <input class="form-control" name="code" required
                       value="{{ values.get('code', '') }}"></label>
    <label>City <input class="form-control" name="city" required
                       value="{{ values.get('city', '') }}"></label>
  {% endcall %}
{% endblock %}
```

Restart the server, log in as administrator and visit `/dialogs`. Try
**Help** and press Escape. Enter a note and cancel. Reopen it to see the
current text, then save. Look for **Input accepted.** once. Try **Set
priority** with **Choose** selected. The browser requires a real choice.
Dismissing an open form sends nothing. Dismissal cannot undo a POST
already sent.

### Correct a rejected submission

Enter more than 40 characters in **Add note** and save. The POST returns
HTTP 422 with the same page. The note form reopens with focus on its error.
Cancel, then reopen the form. Your text remains available. Shorten it and
save. A 303 redirect shows the success message once on a fresh GET.
Try the same steps without JavaScript using the inline form.

Pass a nonblank `error` to the affected dialog and bind the original
values explicitly. Only the first error dialog opens automatically.
Prompts link the field and form to the summary. Custom forms link the form
and leave field-specific annotations to you. Unknown select values show a
blank choice. Browsers normalize textarea line endings.

The handler uses the operation in the URL to choose the expected fields.
It ignores unrelated fields and returns HTTP 400 for missing or duplicate
fields. A blank string or excessive length is correctable. Check length
before trimming and keep the original input for correction. Keep passwords,
file contents and secrets out of the response. Never put drafts in flashes,
session data, URLs or logs. In a real app, handle permission and storage
errors separately and commit changes before flashing success.

### Layout and fallback

With scripts disabled or Bootstrap unavailable, help and forms remain
inline. Try reloading without JavaScript and submitting the same form.
The message macro also works on public pages without authentication.
Forms require authentication enabled for CSRF. Use same-origin actions
from `url_for`. Custom form content supplies labelled inputs only. The
macro provides the form, token, Save and Cancel. Avoid nested forms,
additional submitters, modal triggers and a second `_csrf`.

Custom layouts should copy the local Bootstrap CSS and bundle, then the
`/_starter/submit-once.js` and `/_starter/dialogs.js` module tags from
`core/templates/base.html`. Keep the flash loop for redirected feedback.
See the [dialog reference](helpers.md#dialogs-and-prompts) for parameters.

<!-- {% endraw %} -->
