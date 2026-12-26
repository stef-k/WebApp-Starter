"""Load the immutable defaults and local settings without changing user data."""
from __future__ import annotations

import copy
from ipaddress import IPv6Address
import os
import re
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import tomli_w

from .locales import LOCALE, load_messages

class ConfigError(ValueError):
    """Invalid or unsafe startup configuration."""

def read_utf8(path: Path) -> str:
    """Read installation text with a diagnostic suitable for the command line."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ConfigError(f"Expected UTF-8 text in {path}") from exc

def resources() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])).resolve()

def read_toml(path: Path, *, optional: bool = False) -> dict[str, Any]:
    try:
        with path.open("rb") as stream:
            return tomllib.load(stream)
    except FileNotFoundError as e:
        if optional:
            return {}
        raise ConfigError(f"Missing configuration: {path}") from e
    except (OSError, ValueError) as e:
        raise ConfigError(f"Cannot read TOML: {path}: {e}") from e

def merge(base: dict, overrides: dict) -> dict:
    result = copy.deepcopy(base)
    for k, v in overrides.items():
        result[k] = merge(result[k], v) if isinstance(result.get(k), dict) and isinstance(v, dict) else copy.deepcopy(v)
    return result

def _validate_shape(schema: dict, config: dict, prefix="") -> None:
    for key, value in config.items():
        name = f"{prefix}{key}"
        if key not in schema:
            # Application-specific settings are deliberately namespaced.
            if prefix == "app." and key in ("settings", "scopes") and isinstance(value, dict):
                continue
            raise ConfigError(f"Unknown setting: {name}")
        expected = schema[key]
        if isinstance(expected, dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{name} must be a table")
            _validate_shape(expected, value, name + ".")
        elif type(expected) is not type(value):
            raise ConfigError(f"{name} must be {type(expected).__name__}")

def _validate_host(host: str) -> None:
    message = "server.host requires a hostname or unbracketed IP address. Set the port in server.port."
    if not host or re.search(r"[\s/\\?#@\[\]\x00-\x1f]", host):
        raise ConfigError(message)
    if ":" in host:
        try:
            IPv6Address(host)
        except ValueError as exc:
            raise ConfigError(message) from exc


def _validate_app(app: dict) -> None:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", app["id"]):
        raise ConfigError("app.id must be a stable, filesystem-safe identifier")
    if not app["name"].strip():
        raise ConfigError("app.name cannot be empty")
    if not LOCALE.fullmatch(app["locale"]):
        raise ConfigError("app.locale must match [a-z]{2,3} with optional region like pt-BR")
    for key, label in app.get("scopes", {}).items():
        if not re.fullmatch(r"[a-z0-9_-]+", key):
            raise ConfigError(f"Invalid app.scopes identifier {key!r}. Use lowercase letters, digits, '-' or '_'.")
        if not isinstance(label, str) or not label.strip():
            raise ConfigError(f"app.scopes.{key} must have a nonblank text label")


def _validate(config: dict) -> None:
    _validate_app(config["app"])
    server, features = config["server"], config["features"]
    if features["uploads"] and not features["database"]:
        raise ConfigError("features.uploads requires features.database")
    if not 1 <= config["uploads"]["max_file_size_mb"] <= 100:
        raise ConfigError("uploads.max_file_size_mb must be between 1 and 100")
    diagnostics = config["logging"]
    if diagnostics["level"] not in ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"):
        raise ConfigError("logging.level must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
    if not 1 <= diagnostics["max_size_mb"] <= 100:
        raise ConfigError("logging.max_size_mb must be between 1 and 100")
    if not 1 <= diagnostics["backup_count"] <= 10:
        raise ConfigError("logging.backup_count must be between 1 and 10")
    _validate_host(server["host"])
    if not 1 <= server["port"] <= 65535:
        raise ConfigError("server.port must be between 1 and 65535")
    if not 1 <= server["threads"] <= 64:
        raise ConfigError("server.threads must be between 1 and 64")
    if config["authentication"]["mode"] not in ("password", "accounts"):
        raise ConfigError("authentication.mode must be password or accounts")
    if not 1 <= config["authentication"]["session_minutes"] <= 1440:
        raise ConfigError("authentication.session_minutes must be between 1 and 1440")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,80}\.(sqlite|db)", config["database"]["filename"]):
        raise ConfigError("database.filename must be a simple local .sqlite or .db filename")

def default_data_dir(app_id: str) -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        candidate = Path(os.environ.get("XDG_DATA_HOME", ""))
        base = candidate if candidate.is_absolute() else Path.home() / ".local" / "share"
    return (base / app_id).resolve()

def _resource_path(root: Path, value: str, name: str) -> Path:
    if re.search(r"[\x00-\x1f\x7f-\x9f]", value):
        raise ConfigError(f"{name} contains a control character. Use forward slashes in TOML paths.")
    p = Path(value)
    if p.is_absolute() or p.anchor or ".." in p.parts or not value.strip():
        raise ConfigError(f"{name} must be a relative path inside app/")
    result = (root / p).resolve()
    if not result.is_relative_to(root) or result == root:
        raise ConfigError(f"{name} must stay inside app/ (including symlinks)")
    if result.exists() and not result.is_dir():
        raise ConfigError(f"{name} is not a directory")
    return result

@dataclass(frozen=True)
class Settings:
    values: dict
    defaults: dict
    resource_dir: Path
    data_dir: Path
    static_dir: Path
    template_dir: Path
    fresh: bool
    messages: dict[str, str]

    @property
    def example_path(self) -> Path:
        return self.data_dir / "settings.example.toml"

def _check_identity(directory: Path, app_id: str) -> None:
    marker = directory / ".initialized"
    if marker.is_symlink():
        raise ConfigError("The data directory identity marker cannot be a symbolic link")
    try:
        stored = marker.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return  # New, preconfigured and older installations can lack the marker.
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"Cannot read application identity from {marker}") from exc
    if stored != app_id:
        raise ConfigError(f"Data directory belongs to another application: {directory}. "
                          f"Check --data-dir and restore the original app.id for this installation.")


SETUP_LOCK = ".starter-setup.lock"


def setup_busy(directory: Path) -> ConfigError:
    return ConfigError(f"Setup lock at {directory / SETUP_LOCK}. Stop all processes, inspect the folder "
                       "and remove only the abandoned lock before retrying.")


def _fresh_installation(directory: Path, app_id: str, reserved: bool) -> bool:
    """Only our own setup reservation can coexist with missing settings."""
    fresh = not (directory / "settings.toml").exists()
    lock = directory / SETUP_LOCK
    if fresh and not reserved and (lock.exists() or lock.is_symlink()):
        raise setup_busy(directory)
    _check_identity(directory, app_id)
    if fresh and directory.exists() and any(p != lock or not reserved for p in directory.iterdir()):
        raise ConfigError(f"Missing settings.toml in existing data directory: {directory}. Restore settings; no files changed.")
    return fresh


def load_settings(*, root: Path | None = None, data_dir: Path | None = None,
                  _setup_reserved: bool = False) -> Settings:
    root = (root or resources()).resolve()
    core = read_toml(root / "core" / "defaults.toml")
    app_defaults = read_toml(root / "app" / "defaults.toml", optional=True)
    defaults = merge(core, app_defaults)
    _validate_shape(core, defaults)
    _validate(defaults)
    if data_dir is not None and not data_dir.is_absolute():
        raise ConfigError("--data-dir requires an absolute path")
    directory = (data_dir or default_data_dir(defaults["app"]["id"])).resolve()
    if directory.exists() and not directory.is_dir():
        raise ConfigError(f"Data path is not a directory: {directory}")
    active = directory / "settings.toml"
    fresh = _fresh_installation(directory, defaults["app"]["id"], _setup_reserved)
    active_settings = read_toml(active, optional=fresh)
    active_app = active_settings.get("app", {})
    if isinstance(active_app, dict) and active_app.get("id", defaults["app"]["id"]) != defaults["app"]["id"]:
        raise ConfigError("app.id is an application default and cannot be changed in settings.toml")
    values = merge(defaults, active_settings)
    _validate_shape(core, values)
    for key in values["app"].get("scopes", {}):
        if key not in defaults["app"].get("scopes", {}):
            raise ConfigError(f"Unknown app.scopes.{key}. Remove this label override from settings.toml.")
    _validate(values)
    app_dir = (root / "app").resolve()
    static_dir = _resource_path(app_dir, values["paths"]["static"], "paths.static")
    template_dir = _resource_path(app_dir, values["paths"]["templates"], "paths.templates")
    locale_dir = app_dir / "locales"
    for location in (static_dir, template_dir):
        if location.is_relative_to(locale_dir) or locale_dir.is_relative_to(location):
            raise ConfigError("Application locales must be separate from static and template directories")
    for location in (static_dir, template_dir, locale_dir):
        if location.is_relative_to(directory) or directory.is_relative_to(location):
            raise ConfigError("Application resources and persistent data must not overlap")
    if static_dir.is_relative_to(template_dir) or template_dir.is_relative_to(static_dir):
        raise ConfigError("Static and template directories must be separate")
    messages = load_messages(root, values["app"]["locale"])
    return Settings(values, defaults, root, directory, static_dir, template_dir, fresh, messages)

def _help_entries(tree: dict, prefix=()):
    for key, value in tree.items():
        path = (*prefix, key)
        if isinstance(value, dict):
            yield from _help_entries(value, path)
        elif isinstance(value, str) and value.strip():
            yield path, value.strip()
        else:
            raise ConfigError("app/settings-help.toml must contain non-empty descriptions")


def _table_path(header: str) -> tuple:
    # tomli_w produces valid TOML headers. Let tomllib resolve quoted/dotted keys.
    tree = tomllib.loads(header)
    path = []
    while isinstance(tree, dict) and tree:
        key, tree = next(iter(tree.items()))
        path.append(key)
        if isinstance(tree, list):
            tree = tree[0]
    return tuple(path)


def example_text(defaults: dict, *, root: Path | None = None) -> str:
    from .setting_help import CORE_HELP

    help_text = dict(CORE_HELP)
    developer_help = read_toml((root or resources()) / "app" / "settings-help.toml", optional=True)
    for path, description in _help_entries(developer_help):
        if path[:2] != ("app", "settings") or len(path) < 3:
            raise ConfigError("app/settings-help.toml descriptions belong under [app.settings]")
        help_text[path] = description

    lines = [
        "# SETTINGS REFERENCE | For operators and developers",
        "# This generated file lists defaults. Editing it has no effect on the app.",
        "# Startup order, with later files overriding individual keys",
        "#   1. core/defaults.toml",
        "#   2. app/defaults.toml",
        "#   3. settings.toml in the data folder printed at startup",
        "#",
        "# The values below combine steps 1 and 2. Copy only the sections and keys",
        "# you want to change into settings.toml, then restart. No rebuild needed.",
        "# To refresh the data-folder copy, remove only settings.example.toml and restart.",
        "# See docs/configuration.md in the source project.",
        "",
    ]
    table = ()
    # Add only whole-line TOML comments to the serializer's output. The original
    # values and TOML structure remain untouched, even for complex app settings.
    assignment = re.compile(r'^([A-Za-z0-9_-]+|"(?:\\.|[^"\\])*") = ')
    for line in tomli_w.dumps(defaults).rstrip("\n").split("\n"):
        path = None
        if line.startswith("["):
            table = _table_path(line)
            if table in help_text:
                path = table
        else:
            match = assignment.match(line)
            if match:
                key = next(iter(tomllib.loads(match.group(1) + " = 0")))
                path = (*table, key)
        if path is not None:
            description = help_text.get(path)
            if path[:2] == ("app", "scopes"):
                description = "Application-defined scope. You may override its nonblank label, keeping the same key."
            if description is None and path[:2] == ("app", "settings"):
                description = "Application-defined setting; see the application's documentation for accepted values."
            if description:
                lines.extend("# " + re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", lambda match: f"\\u{ord(match.group()):04x}", part) for part in description.splitlines())
        lines.append(line)
    return "\n".join(lines) + "\n"


def _write_once(path: Path, text: str) -> None:
    # Publish a complete file atomically without replacing an existing file.
    fd, temp = tempfile.mkstemp(prefix=".settings-", dir=path.parent, text=True)
    tmp = Path(temp)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(tmp, path)
        except FileExistsError:
            pass
    finally:
        tmp.unlink(missing_ok=True)

def initialize(settings: Settings, *, reference: str | None = None) -> None:
    if reference is None:
        reference = example_text(settings.defaults, root=settings.resource_dir)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    active = settings.data_dir / "settings.toml"
    if settings.fresh:
        _write_once(active, """# INSTALLATION SETTINGS | For the person running this app
# Edit this file in the data folder printed at startup.
#
# Startup order, with later files overriding individual keys
#   1. core/defaults.toml           framework defaults
#   2. app/defaults.toml            application defaults
#   3. settings.toml                <-- this file
#
# Copy only the keys you need and their section headings from settings.example.toml.
# Restart to apply changes. No rebuild needed. Remove a key to inherit its default.
# Keep this file even when empty. See docs/configuration.md in the source project.
#
# Example override (remove the leading # from both lines to use it)
# [server]
# port = 5010
""")
    elif not active.is_file():
        raise ConfigError(f"Missing settings.toml in existing data directory: {settings.data_dir}")
    _write_once(settings.data_dir / ".initialized", settings.defaults["app"]["id"] + "\n")
    # Another first launch may have claimed this directory since load_settings.
    _check_identity(settings.data_dir, settings.defaults["app"]["id"])
    _write_once(settings.example_path, reference)

