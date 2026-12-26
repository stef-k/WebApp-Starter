"""Presentation resources and default HTML errors for the starter."""
from html import escape
from pathlib import Path

from flask import Flask, g, render_template, request, send_file
from jinja2 import TemplateError
from werkzeug.exceptions import HTTPException, InternalServerError

from .config import ConfigError


def _may_write():
    return request.method not in {"GET", "HEAD", "OPTIONS"}


def _error_reference(diagnostics, error, status, *, rendering=False):
    """Report at most once, even if the primary report returned no reference."""
    if rendering and hasattr(g, "starter_error_reference"):
        return g.starter_error_reference
    if diagnostics is None or not diagnostics.active:
        return None
    operation, phase = ("error_page", "render") if rendering else ("request", "dispatch")
    try:
        return diagnostics.event(
            "ERROR", operation, phase, "failed", error=error, status=status,
            write_outcome="unknown" if _may_write() else "none",
        )
    except Exception:
        # Even a failing reporter must leave the original response available.
        return None


def _standalone_error(response, reference):
    """Replace only the failed representation, keeping the HTTP protocol headers."""
    warning = ""
    if _may_write():
        warning = "<p>Check whether your changes took effect before trying again.</p>"
    detail = f"<p>Reference <code>{escape(reference)}</code></p>" if reference else ""
    for field in ("Content-Encoding", "Content-Language", "Content-Location", "Content-MD5",
                  "ETag", "Last-Modified", "Digest", "Content-Digest", "Repr-Digest"):
        response.headers.pop(field, None)
    response.content_type = "text/html; charset=utf-8"
    response.headers["Cache-Control"] = "no-store"
    response.set_data(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Page unavailable</title>'
        f'<h1>Error {response.status_code}</h1><p>This page is unavailable.</p>{warning}{detail}'
        '<p><a href="/">Return home</a></p></html>'
    )


class StarterApp(Flask):
    def log_exception(self, exc_info):
        """Flask calls this once before selecting an application 500 handler."""
        diagnostics = self.extensions.get("starter_diagnostics")
        if diagnostics is None or not diagnostics.active:
            return super().log_exception(exc_info)
        g.starter_error_reference = _error_reference(diagnostics, exc_info[1], 500)

    def make_response(self, rv):
        """Style Flask's remaining default errors after application handlers run."""
        if not isinstance(rv, HTTPException) or rv.response is not None or not rv.code or rv.code < 400:
            return super().make_response(rv)
        response = rv.get_response(request.environ)
        if response.mimetype != "text/html" or response.is_streamed or response.direct_passthrough:
            return response
        message = InternalServerError.description if rv.code == 500 else rv.description
        try:
            body = render_template("starter_error.html", code=rv.code, name=rv.name,
                                   message=message, server_error=rv.code == 500,
                                   error_reference=getattr(g, "starter_error_reference", None)).encode("utf-8")
        except Exception as error:
            reference = _error_reference(self.extensions.get("starter_diagnostics"), error,
                                         response.status_code, rendering=True)
            _standalone_error(response, reference)
        else:
            response.set_data(body)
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
