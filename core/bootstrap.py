"""Flask composition root. Business routes are registered before fallback routes."""
from pathlib import Path
import re
from typing import Callable
from urllib.parse import urlencode

from flask import Flask, render_template, request, send_file
from jinja2 import ChoiceLoader, FileSystemLoader
from werkzeug.exceptions import MethodNotAllowed, NotFound
from werkzeug.routing import RequestRedirect

from .config import ConfigError, Settings
from .diagnostics import Diagnostics
from .helpers import starter_text
from .presentation import StarterApp, register_assets
from .richtext import richtext

def _public_file(settings: Settings, relative: str):
    try:
        candidate = (settings.static_dir / relative).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return None
    if not candidate.is_relative_to(settings.static_dir) or not candidate.is_file():
        return None
    # Symlink targets may not point to private storage, even if a path changes after startup.
    if candidate.is_relative_to(settings.data_dir):
        return None
    return send_file(candidate, conditional=True)

# Retain the converter and its arguments, ignoring only the handler parameter name.
_PARAMETER = re.compile(r"<(\w+(?:\(.*?\))?:)?\w+>")


def _check_routes(app: Flask) -> None:
    converters = app.url_map.converters

    def parameter(match):
        spec = match.group(1) or "default:"
        if spec == "string:" and converters["string"] is converters["default"]:
            spec = "default:"
        return f"<{spec}>"

    seen = {}
    for rule in app.url_map.iter_rules():
        pattern = _PARAMETER.sub(parameter, rule.rule)
        for method in sorted(rule.methods or ()):
            if method == "OPTIONS":
                continue
            key = (pattern, method, rule.subdomain, rule.host, rule.websocket)
            if key in seen:
                raise ConfigError(f"Conflicting route: {method} {rule.rule} ({seen[key]} and {rule.endpoint})")
            seen[key] = rule.endpoint


def _page_url(page):
    # A query-only link keeps the current route, including any path parameters.
    query = request.args.to_dict(flat=False)
    query["page"] = [page]
    return "?" + urlencode(query, doseq=True)


def _without_images(value, *, image_url=None):
    """Disabled installations never invoke an application image resolver."""
    return richtext(value)

def create_app(settings: Settings, *, register: Callable[[Flask], None] | None = None,
               check_only: bool = False) -> Flask:
    """Build the app. Configuration checks require a standalone account store."""
    app = StarterApp("webapp_starter", static_folder=None, template_folder=None)
    app.extensions["starter_diagnostics"] = Diagnostics()
    app.extensions["starter_messages"] = settings.messages
    app.jinja_env.globals["starter_text"] = starter_text
    app.config["STARTER_SETTINGS"] = settings.values
    app.config["STARTER_DATA_DIR"] = settings.data_dir
    app.jinja_loader = ChoiceLoader([
        FileSystemLoader(str(settings.template_dir)),
        FileSystemLoader(str(settings.resource_dir / "core" / "templates")),
    ])
    app.jinja_env.globals["starter_name"] = settings.values["app"]["name"]
    app.jinja_env.globals["starter_page_url"] = _page_url
    uploads = settings.values["features"]["uploads"]
    app.jinja_env.filters["richtext"] = richtext if uploads else _without_images
    from .security import accounts_mode, current_account, has_role, has_scope, is_authenticated, init_auth
    app.jinja_env.globals.update(accounts_mode=accounts_mode, current_account=current_account,
                                 has_role=has_role, has_scope=has_scope, is_authenticated=is_authenticated)
    if settings.values["features"]["authentication"]:
        init_auth(app, settings, check_only=check_only)
    if settings.values["features"]["database"]:
        from .database import Database
        app.extensions["starter_database"] = Database(settings)
        if uploads:
            from .uploads import init_cleanup
            init_cleanup(app, app.extensions["starter_database"])
    # Explicit import only at the composition boundary; no arbitrary import from TOML.
    if register is None:
        from app import register
    register(app)
    register_assets(app, settings.resource_dir / "core" / "ui")
    _check_routes(app)

    try:
        app.url_map.bind("localhost").match("/", method="GET")
        has_index = True
    except (NotFound, MethodNotAllowed):
        has_index = False
    except RequestRedirect:
        has_index = True

    if not has_index:
        @app.get("/")
        def starter_index():
            result = _public_file(settings, "index.html")
            return result if result is not None else render_template("welcome.html")

    @app.before_request
    def public_static_fallback():
        # Only unmatched GET/HEAD. An app route's own 404 (or method restriction)
        # cannot accidentally turn into a static-file response.
        if request.method not in {"GET", "HEAD"} or not isinstance(request.routing_exception, NotFound):
            return None
        name = request.path.lstrip("/")
        if not name or Path(name).anchor or ".." in Path(name).parts:
            return None
        # Both /style.css and conventional /static/style.css work.
        if name.startswith("static/"):
            name = name[len("static/"):]
        return _public_file(settings, name)

    _check_routes(app)
    return app

