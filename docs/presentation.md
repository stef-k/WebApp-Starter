# Customize the presentation

<!-- {% raw %} -->

Dynamic pages inherit `core/templates/base.html`. The app template folder
takes precedence. Keep the existing `title` and `content` blocks. The
`navigation` block contains app links. Account controls stay separate.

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

Reserve the `starter_ui` endpoint and these eight public files under
`/_starter/`. The base layout loads Bootstrap CSS and JavaScript,
`starter.css`, `theme.js` and `editor-loader.js` even on the login page.
The editor loads `editor.js`, `editor-images.js` and `tiptap.min.js`
when an eligible field appears. The two Bootstrap filenames are
`bootstrap.min.css` and `bootstrap.bundle.min.js`.

Application static files still require login on private sites.
Keep styles needed before authentication in the login template or the
bundled presentation resources.

## Recover when the error page breaks

The default HTML error page uses `starter_error.html` and your layout. If
rendering fails, visitors still receive the original HTTP status and a
standalone English page with a home link. It needs no templates, scripts or
database. When [diagnostics](diagnostics.md) are active, the page shows a
reference if the report was delivered. Look up the original unexpected
failure first. For an ordinary HTTP error such as a missing page, look for
an `error_page` event during `render`.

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
