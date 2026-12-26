"""Optional password or named-account authentication; disabled for public sites."""
from __future__ import annotations

import functools
import getpass
import hmac
import json
import os
import secrets
import sys
import tempfile
import threading
import time
import warnings
from pathlib import Path

from flask import Blueprint, abort, current_app, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .config import ConfigError, Settings, _write_once, initialize
from .helpers import starter_text
from .accounts import Accounts, AccountError, ROLES

def _auth_path(settings: Settings) -> Path:
    return settings.data_dir / "auth.json"

def load_state(settings: Settings) -> dict:
    try:
        if _auth_path(settings).is_symlink():
            raise ValueError("Invalid auth state path")
        state = json.loads(_auth_path(settings).read_text(encoding="utf-8"))
        if (
            not isinstance(state, dict)
            or not isinstance(state.get("password_hash"), str)
            or not state["password_hash"].startswith("scrypt:")
            or state["password_hash"].count("$") != 2
            or not isinstance(state.get("session_key"), str)
            or len(bytes.fromhex(state["session_key"])) != 32
        ):
            raise ValueError("Invalid auth state")
        return state
    except (OSError, ValueError, TypeError) as exc:
        raise ConfigError("Authentication is enabled but auth.json is missing or invalid. Stop the server and run --set-password locally.") from exc

def set_password(settings: Settings, password: str, *, replace: bool = True) -> None:
    if not settings.values["features"]["authentication"]:
        raise ConfigError("Enable features.authentication before setting a password")
    if settings.values["authentication"]["mode"] != "password":
        raise ConfigError("Use named-account password setup in accounts mode")
    if not 12 <= len(password) <= 1024:
        raise ConfigError("Password must contain 12–1024 characters")
    initialize(settings)
    state = {
        "password_hash": generate_password_hash(password, method="scrypt"),
        "session_key": secrets.token_hex(32),
    }
    # Publish both fields in one atomic replacement; a changed password also
    # rotates the signing key, invalidating prior sessions on restart.
    fd, filename = tempfile.mkstemp(prefix=".auth-", dir=settings.data_dir)
    temp = Path(filename)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(state, file)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        if replace:
            os.replace(temp, _auth_path(settings))
        else:
            try:
                os.link(temp, _auth_path(settings))
            except FileExistsError as exc:
                raise ConfigError("Another process initialized authentication; restart the server.") from exc
        _write_once(settings.data_dir / ".auth-initialized", "1\n")
    finally:
        temp.unlink(missing_ok=True)

def interactive_console() -> bool:
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        return False
    if sys.platform == "win32":
        # Windows reports NUL as a character device (isatty can be true),
        # but getpass uses the actual console and would hang unattended.
        import ctypes
        import msvcrt
        from ctypes import wintypes
        try:
            handle = msvcrt.get_osfhandle(sys.stdin.fileno())
            mode = wintypes.DWORD()
            check = ctypes.windll.kernel32.GetConsoleMode
            check.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            check.restype = wintypes.BOOL
            return bool(check(handle, ctypes.byref(mode)))
        except (OSError, ValueError):
            return False
    return True

def _read_password():
    if not interactive_console():
        raise ConfigError("Password setup needs a local interactive terminal. Run --set-password.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            first = getpass.getpass("New password (at least 12 characters): ")
            second = getpass.getpass("Repeat password: ")
    except (getpass.GetPassWarning, EOFError) as exc:
        raise ConfigError("Cannot read a hidden password in this terminal") from exc
    if first != second:
        raise ConfigError("Passwords do not match")
    return first


def prompt_password(settings: Settings, *, replace: bool = True, username=None) -> None:
    if not settings.values["features"]["authentication"]:
        raise ConfigError("Enable features.authentication before setting a password")
    if settings.values["authentication"]["mode"] == "accounts":
        store = Accounts(settings)
        fresh = store.is_fresh()
        if not fresh and not replace:
            raise ConfigError("Another process initialized accounts; restart")
        name = username or "admin"
        if not fresh and username is None:
            raise ConfigError("Specify --username for an existing account password reset")
        try:
            if fresh:
                store.setup(name, _read_password())
            else:
                store.reset_local(name, _read_password())
        except AccountError as exc:
            raise ConfigError(str(exc)) from exc
        return
    if username is not None:
        raise ConfigError("--username is available only in accounts mode")
    set_password(settings, _read_password(), replace=replace)


def first_run_auth(settings: Settings, *, allow_prompt: bool = True) -> None:
    if not settings.values["features"]["authentication"]:
        return
    if settings.values["authentication"]["mode"] == "accounts":
        store = Accounts(settings)
        if store.is_fresh():
            if not allow_prompt:
                raise ConfigError("Account mode requires local setup. Run --set-password before unattended startup.")
            print("Create the initial administrator account: admin", flush=True)
            prompt_password(settings, replace=False)
        store.prepare()
        _write_once(store.marker, store.app_id + "\n")
        return
    if not _auth_path(settings).exists() and not (settings.data_dir / ".auth-initialized").exists():
        # First use only. Missing credentials for an established installation
        # must never be treated as a fresh setup.
        if not allow_prompt:
            raise ConfigError("Authentication needs local setup. Run --set-password before unattended startup.")
        prompt_password(settings, replace=False)
    load_state(settings)

def csrf_token() -> str:
    if not current_app.config.get("STARTER_AUTH_ENABLED"):
        raise RuntimeError("CSRF helper requires authentication to be enabled")
    token = session.get("_csrf")
    if not isinstance(token, str):
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token

def accounts_mode():
    return current_app.config.get("STARTER_AUTH_MODE") == "accounts"


def current_account():
    if not current_app.config.get("STARTER_AUTH_ENABLED"):
        return None
    if not accounts_mode():
        if session.get("admin") is not True:
            return None
        scopes = current_app.config["STARTER_SETTINGS"]["app"].get("scopes", {})
        return {"username": "admin", "role": "admin", "scopes": tuple(sorted(scopes))}
    if "starter_account" not in g:
        g.starter_account = current_app.extensions["starter_accounts"].session_user(
            session.get("user_id"), session.get("revision"))
    return g.starter_account


def is_authenticated() -> bool:
    return current_account() is not None


def has_role(*roles):
    user = current_account()
    return user is not None and user["role"] in roles


def has_scope(key: str) -> bool:
    """Check exact membership in the signed-in user's effective application scopes."""
    user = current_account()
    return user is not None and key in user["scopes"]


def login_required(view):
    @functools.wraps(view)
    def protected(*args, **kwargs):
        if not current_app.config.get("STARTER_AUTH_ENABLED"):
            abort(503, description=starter_text("auth.disabled"))
        if not is_authenticated():
            return redirect(url_for("starter_auth.login")) if request.method in {"GET", "HEAD"} else abort(403)
        return view(*args, **kwargs)
    return protected


def roles_required(*roles):
    if not roles or any(role not in ROLES for role in roles):
        raise ValueError("roles_required expects one or more known roles")
    return _require(lambda: has_role(*roles))


def scopes_required(*keys: str):
    """Require a signed-in user with at least one of the specified scope keys."""
    if not keys or any(not isinstance(key, str) or not key for key in keys):
        raise ValueError("scopes_required expects one or more scope identifiers")
    return _require(lambda: any(has_scope(key) for key in keys))


def _require(allowed):
    def decorate(view):
        @login_required
        @functools.wraps(view)
        def protected(*args, **kwargs):
            if not allowed():
                abort(403)
            return view(*args, **kwargs)
        return protected
    return decorate

class LoginThrottle:
    """Bounded per-process, per-peer throttling; don't trust forwarded headers."""
    def __init__(self):
        self.lock = threading.Lock()
        self.attempts = {}

    def allow(self, peer):
        with self.lock:
            now = time.monotonic()
            self.attempts = {k: (expiry, n) for k, (expiry, n) in self.attempts.items() if expiry > now}
            if peer not in self.attempts and len(self.attempts) >= 1024:
                return False
            expiry, count = self.attempts.get(peer, (now + 60, 0))
            if count >= 5:
                return False
            self.attempts[peer] = (expiry, count + 1)
            return True

    def clear(self, peer):
        with self.lock:
            self.attempts.pop(peer, None)

def init_auth(app, settings: Settings, *, check_only: bool = False) -> None:
    options = settings.values["authentication"]
    named = options["mode"] == "accounts"
    if named:
        store = Accounts(settings)
        store.validate(require_standalone=check_only)
        app.extensions["starter_accounts"] = store
        # Account sessions do not survive restart or a database restore.
        app.secret_key = secrets.token_bytes(32)
    else:
        state = load_state(settings)
        app.secret_key = bytes.fromhex(state["session_key"])
    app.config.update(
        STARTER_AUTH_ENABLED=True,
        STARTER_AUTH_MODE=options["mode"],
        SESSION_COOKIE_NAME=f"{settings.values['app']['id']}-session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=options["secure_cookie"],
        PERMANENT_SESSION_LIFETIME=options["session_minutes"] * 60,
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    auth = Blueprint("starter_auth", __name__)
    throttle = LoginThrottle()
    account_throttle = LoginThrottle() if named else None

    @auth.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            peer = request.remote_addr or "unknown"
            if not throttle.allow(peer):
                return render_template("starter_login.html", error=starter_text("auth.throttled")), 429
            password = request.form.get("password", "")
            username = request.form.get("username", "") if named else ""
            # A known low-privilege password must not reset another account's
            # failed-login budget. Normalize case exactly as the account store does.
            account_key = username[:64].lower()
            if named and not account_throttle.allow(account_key):
                return render_template("starter_login.html", error=starter_text("auth.throttled")), 429
            user = None
            try:
                if named:
                    user = store.authenticate(username, password)
                    valid = user is not None
                else:
                    valid = len(password) <= 1024 and check_password_hash(state["password_hash"], password)
            except ValueError:
                valid = False
            if valid:
                throttle.clear(peer)
                if named:
                    account_throttle.clear(account_key)
                session.clear()
                if named:
                    session.update(user_id=user["id"], revision=user["revision"])
                    store.record_login(user)
                else:
                    session["admin"] = True
                session.permanent = True
                csrf_token()
                return redirect("/")
            error = starter_text("auth.invalid_credentials" if named else "auth.invalid_password")
            return render_template("starter_login.html", error=error), 401
        if is_authenticated():
            return redirect("/")
        return render_template("starter_login.html", error=None)

    @auth.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("starter_auth.login"))

    if named:
        from .account_views import register_account_views
        register_account_views(auth)
    app.register_blueprint(auth)
    app.jinja_env.globals.update(csrf_token=csrf_token, is_authenticated=is_authenticated,
                               accounts_mode=accounts_mode, has_role=has_role, current_account=current_account)

    @app.before_request
    def guard():
        # Require a same-session token on every state-changing request,
        # including login/logout, when authentication is enabled.
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            expected = session.get("_csrf")
            supplied = request.headers.get("X-CSRF-Token") or request.form.get("_csrf", "")
            if not isinstance(expected, str) or not isinstance(supplied, str) or not hmac.compare_digest(expected.encode(), supplied.encode()):
                abort(400, description=starter_text("auth.csrf"))
        if options["require_login"] and request.endpoint not in {"starter_auth.login", "starter_ui"} and not is_authenticated():
            # Gate before public-static fallback; even static documents may be private.
            if request.method in {"GET", "HEAD"}:
                return redirect(url_for("starter_auth.login"))
            abort(403)
        return None

    @app.after_request
    def no_cache(response):
        # Do not place authenticated content or credentials in browser/proxy caches.
        response.headers["Cache-Control"] = "no-store"
        return response

