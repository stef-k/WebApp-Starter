"""User-facing feedback in pages using the shared starter layout."""
from pathlib import Path

from flask import flash, redirect, render_template_string
from markupsafe import Markup

from core.bootstrap import create_app
from core.config import load_settings
from core.security import set_password

ROOT = Path(__file__).resolve().parents[1]


def test_inline_alert_and_redirect_feedback(tmp_path):
    app = create_app(load_settings(root=ROOT, data_dir=tmp_path))

    @app.get("/notice")
    def notice():
        return render_template_string("""
            {% extends "base.html" %}
            {% set starter_flash_auto_dismiss = true %}
            {% block content %}
              {% from "components/feedback.html" import alert with context %}
              {{ alert(text, 'warning', dismissible=true) }}
            {% endblock %}
        """, text=Markup("<b>plain text</b>"))

    @app.post("/save")
    def save():
        flash("Saved.", "success")
        flash("Saved.", "success")
        flash("Check.", "error")
        flash("Other.", 'custom"')
        return redirect("/notice", code=303)

    client = app.test_client()
    inline = client.get("/notice")
    assert "Set-Cookie" not in inline.headers
    assert "alert-warning" in inline.text and "&lt;b&gt;plain text&lt;/b&gt;" in inline.text
    app.secret_key = "test-only"  # Enable Flask sessions for the redirect.
    result = client.post("/save", follow_redirects=True).text
    assert result.count("Saved.") == 2 and result.count("data-auto-dismiss") == 2
    assert result.index("alert-success") < result.index("alert-danger") < result.index("alert-info")
    assert 'role="alert"' in result and 'role="status"' in result
    assert "Saved." not in client.get("/notice").text


def test_dialog_forms_render_inline_with_native_controls(tmp_path):
    settings_file = tmp_path / "settings.toml"
    settings_file.write_text("[features]\nauthentication=true\n", encoding="utf-8")
    settings = load_settings(root=ROOT, data_dir=tmp_path)
    set_password(settings, "synthetic password")
    app = create_app(settings)
    with app.test_request_context():
        page = render_template_string("""
            {% import 'components/dialogs.html' as ui with context %}
            {{ ui.message('help', 'Help', 'About', text) }}
            {{ ui.prompt('note', 'Note', 'Add note', '/note', 'note', 'Note',
                         value='\\nfirst', kind='textarea', error=text) }}
            {{ ui.prompt('rank', 'Rank', 'Rank', '/rank', 'rank', 'Rank',
                         kind='select', required=true, value='unmatched', error='  ',
                         choices=[('low', 'Low'), ('high', 'High'), ('', 'Choose')]) }}
            {% call ui.form_dialog('contact', 'Contact', 'Edit', '/contact', error='Check city') %}
              <input name="city">
            {% endcall %}
        """, text=Markup("<b>plain text</b>"))
        assert page.count('name="_csrf"') == page.count('data-starter-submit-once') == 3
        assert '<input name="city">' in page and ">\n\nfirst</textarea>" in page
        assert page.index('value="" selected>Choose') < page.index(">Low") < page.index(">High")
        assert "unmatched" not in page
        assert page.count('&lt;b&gt;plain text&lt;/b&gt;') == 2
        assert page.count('aria-describedby="note-error"') == 2
        assert page.count('aria-invalid="true"') == 1
        assert 'aria-describedby="contact-error"' in page and 'rank-error' not in page
        assert page.count('role="alert" tabindex="-1"') == 2
