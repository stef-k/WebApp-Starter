"""Presentation resources and default HTML errors for the starter."""
from pathlib import Path

from flask import Flask, g, render_template, request, send_file
from jinja2 import TemplateError
from werkzeug.exceptions import HTTPException, InternalServerError

from .config import ConfigError


class StarterApp(Flask):
    def log_exception(self, exc_info):
        """Flask calls this once before selecting an application 500 handler."""
        diagnostics = self.extensions.get("starter_diagnostics")
        if diagnostics is None or not diagnostics.active:
            return super().log_exception(exc_info)
        g.starter_error_reference = diagnostics.event("ERROR", "request", "dispatch", "failed",
                                                       error=exc_info[1], status=500)

    def make_response(self, rv):
        """Style Flask's remaining default errors after application handlers run."""
        if not isinstance(rv, HTTPException) or rv.response is not None or not rv.code or rv.code < 400:
            return super().make_response(rv)
        response = rv.get_response(request.environ)
        if response.mimetype == "text/html":
            message = InternalServerError.description if rv.code == 500 else rv.description
            response.set_data(render_template("starter_error.html", code=rv.code, name=rv.name,
                                              message=message, server_error=rv.code == 500,
                                              error_reference=getattr(g, "starter_error_reference", None)))
        return response


def require_templates(app: Flask, *names: str) -> None:
    """Load the app's required templates during registration without rendering them."""
    for name in names:
        try:
            app.jinja_env.get_template(name)
        except (TemplateError, OSError, UnicodeError) as exc:
            folder = app.config["STARTER_SETTINGS"]["paths"]["templates"]
            raise ConfigError(f"Check paths.templates ({folder!r}). Cannot load required template {name}.") from exc


def register_assets(app: Flask, root: Path) -> None:
    """Reserve literal file routes, never the containing directory."""
    if "starter_ui" in app.view_functions:
        raise ConfigError("Conflicting route endpoint: starter_ui")

    def serve_asset(filename):
        return send_file(root / filename, conditional=True)

    for name in ("bootstrap.min.css", "bootstrap.bundle.min.js", "starter.css", "theme.js",
                 "editor-loader.js", "editor.js", "editor-images.js", "tiptap.min.js"):
        app.add_url_rule(f"/_starter/{name}", "starter_ui", serve_asset, defaults={"filename": name})
