"""Presentation resources and default HTML errors for the starter."""
from contextlib import suppress
from html import escape
from pathlib import Path

from flask import Flask, Request, current_app, g, render_template, request, request_finished, send_file
from jinja2 import TemplateError
from werkzeug.exceptions import HTTPException, default_exceptions

from .config import ConfigError
from .helpers import starter_text
from .locales import ENGLISH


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


def _error_text(error):
    """Keep application guidance except for 500, which always uses a safe explanation."""
    suffix = f"_{error.code}"
    if f"error.title{suffix}" not in ENGLISH:
        if current_app.config["STARTER_SETTINGS"]["app"]["locale"] == "en":
            return error.name, error.description
        suffix = ""
    standard = getattr(default_exceptions.get(error.code), "description", None)
    if error.code != 500 and error.description and error.description != getattr(error, "_starter_default", standard):
        message = error.description
    else:
        message = starter_text(f"error.message{suffix}")
    return starter_text(f"error.title{suffix}"), message


def _standalone_html(locale, messages, code, reference):
    status = messages["error.status"].format(code=code)
    warning = f'<p>{escape(messages["error.warning"])}</p>' if _may_write() else ""
    detail = f'<p>{escape(messages["error.reference"])} <code>{escape(reference)}</code></p>' if reference else ""
    return (
        f'<!doctype html><html lang="{escape(locale)}"><meta charset="utf-8">'
        f'<title>{escape(messages["error.title"])}</title>'
        f'<h1>{escape(status)}</h1><p>{escape(messages["error.message"])}</p>{warning}{detail}'
        f'<p><a href="/">{escape(messages["error.home"])}</a></p></html>'
    ).encode("utf-8")


def _standalone_error(response, reference):
    """Replace only the failed representation, keeping the HTTP protocol headers."""
    try:
        locale = current_app.config["STARTER_SETTINGS"]["app"]["locale"]
        messages = current_app.extensions["starter_messages"]
        body = _standalone_html(locale, messages, response.status_code, reference)
    except Exception:
        body = _standalone_html("en", ENGLISH, response.status_code, reference)
    for field in ("Content-Encoding", "Content-Language", "Content-Location", "Content-MD5",
                  "ETag", "Last-Modified", "Digest", "Content-Digest", "Repr-Digest"):
        response.headers.pop(field, None)
    response.content_type = "text/html; charset=utf-8"
    response.headers["Cache-Control"] = "no-store"
    response.set_data(body)


class _StarterRequest(Request):
    def on_json_loading_failed(self, e):
        """Identify framework guidance without rewriting the error seen by app handlers."""
        try:
            return super().on_json_loading_failed(e)
        except HTTPException as error:
            error._starter_default = error.description
            raise


class _StarterGlobals(Flask.app_ctx_globals_class):
    @property
    def starter_error_reference(self):
        """Keep the public g attribute tied to the active request, including streams."""
        if not request or getattr(request, "_starter_error_app", None) != current_app:
            raise AttributeError("starter_error_reference")
        return request._starter_error_reference


class StarterApp(Flask):
    request_class = _StarterRequest
    app_ctx_globals_class = _StarterGlobals

    def log_exception(self, exc_info):
        """Flask calls this once before selecting an application 500 handler."""
        diagnostics = self.extensions.get("starter_diagnostics")
        if diagnostics is None or not diagnostics.active:
            return super().log_exception(exc_info)
        # A reported error can have no reference when delivery was filtered.
        request._starter_error_reference = _error_reference(diagnostics, exc_info[1], 500)
        request._starter_error_app = self

    def finalize_request(self, rv, from_error_handler=False):
        """Keep Flask's error response without logging a second, raw traceback."""
        if not from_error_handler or not hasattr(g, "starter_error_reference"):
            return super().finalize_request(rv, from_error_handler)
        # Mirror Flask 3.1.3's error path only for requests handled by log_exception.
        # Flask otherwise calls logger.exception directly if either callback fails.
        response = self.make_response(rv)
        with suppress(Exception):
            response = self.process_response(response)
            request_finished.send(self, _async_wrapper=self.ensure_sync, response=response)
        return response

    def make_response(self, rv):
        """Style Flask's remaining default errors after application handlers run."""
        if not isinstance(rv, HTTPException) or rv.response is not None or not rv.code or rv.code < 400:
            return super().make_response(rv)
        response = rv.get_response(request.environ)
        if response.mimetype != "text/html" or response.is_streamed or response.direct_passthrough:
            return response
        try:
            name, message = _error_text(rv)
            body = render_template("starter_error.html", code=rv.code, name=name,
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
                 "feedback.js", "dialogs.js", "confirm.js", "submit-once.js", "table-search.js",
                 "editor-loader.js", "editor.js", "editor-images.js", "tiptap.min.js"):
        app.add_url_rule(f"/_starter/{name}", "starter_ui", serve_asset, defaults={"filename": name})
