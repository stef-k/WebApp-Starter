# Customize the presentation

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
query in the handler. See the [inventory list](../examples/inventory/app/templates/inventory_list.html)
for filters and paging. To share navigation across app templates, extend
`base.html` in an app layout such as `reports_layout.html` and make those
pages extend that file. Use `request.endpoint` to mark the current link.

## A form with a shared heading and actions

For a protected POST endpoint with authentication enabled, follow
[the equipment form](../examples/inventory/app/templates/inventory_form.html).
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

Only `/_starter/bootstrap.min.css`, `/_starter/bootstrap.bundle.min.js`,
`/_starter/starter.css` and `/_starter/theme.js` are public presentation
resources even before login. Reserve these routes and the `starter_ui`
endpoint. Application static files still require login on private sites.
Keep styles needed before authentication in the login template or the
bundled presentation resources.

## Update Bootstrap

The [official distribution](https://getbootstrap.com/docs/5.3/getting-started/download/)
is pinned to **5.3.9**. The CSS and JavaScript bundle (including Popper) are
unmodified compiled files from the
[registry archive](https://registry.npmjs.org/bootstrap/-/bootstrap-5.3.9.tgz).
No package manager, CDN or network connection is needed to run the app.

1. Choose a stable Bootstrap 5 release. Download the matching registry
   archive and inspect the license and upstream release notes.
2. Copy `package/dist/css/bootstrap.min.css`, `package/dist/js/bootstrap.bundle.min.js`
   and `package/LICENSE` into `core/ui/` by basename. Verify the SHA-384
   digests against the official download page's integrity strings using
   `openssl dgst -sha384 -binary FILE | openssl base64 -A` for each asset.
3. Refresh the version, archive link and SHA-256 values below. Run the
   tests, build both apps and run the packaged smoke checks. Verify
   anonymous login, navigation, keyboard focus and both color modes
   offline in a real browser, including a narrow screen.

```text
bc0cd18d94c028f1c0b62ec9fdaddcb9921c1e07c29cf52dc7df8cca9daf2488  core/ui/LICENSE
4ad2ad30a7df1fa0a615c4cfeb1aeffbe92019a8dff0262c99464acbd56dca5c  core/ui/bootstrap.bundle.min.js
9caac977a0af0c2229abd397eee3345899c4020da2a1a0b711c1cc543fe3719d  core/ui/bootstrap.min.css
```
