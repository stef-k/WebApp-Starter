"""User-facing feedback in pages using the shared starter layout."""
from pathlib import Path

from flask import flash, redirect, render_template_string
from markupsafe import Markup

from core.bootstrap import create_app
from core.config import load_settings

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
