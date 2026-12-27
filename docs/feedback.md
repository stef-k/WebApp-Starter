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

<!-- {% endraw %} -->
