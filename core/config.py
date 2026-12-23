"""Load the immutable defaults and local settings without changing user data."""
from __future__ import annotations

import copy
import os
import re
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import tomli_w

class ConfigError(ValueError):
    """Invalid or unsafe startup configuration."""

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
            if name == "app.settings" and isinstance(value, dict):
                continue
            raise ConfigError(f"Unknown setting: {name}")
        expected = schema[key]
        if isinstance(expected, dict):
            if not isinstance(value, dict):
                raise ConfigError(f"{name} must be a table")
            _validate_shape(expected, value, name + ".")
        elif type(expected) is not type(value):
            raise ConfigError(f"{name} must be {type(expected).__name__}")

def _validate(config: dict) -> None:
    app, server, features = config["app"], config["server"], config["features"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", app["id"]):
        raise ConfigError("app.id must be a stable, filesystem-safe identifier")
    if not app["name"].strip():
        raise ConfigError("app.name cannot be empty")
    if not server["host"].strip() or any(c.isspace() for c in server["host"]):
        raise ConfigError("server.host must be a hostname or IP address")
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

    @property
    def example_path(self) -> Path:
        return self.data_dir / "settings.example.toml"

def load_settings(*, root: Path | None = None, data_dir: Path | None = None) -> Settings:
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
    fresh = not active.exists()
    if fresh and directory.exists() and any(directory.iterdir()):
        raise ConfigError(f"Missing settings.toml in existing data directory: {directory}. Restore settings; no files changed.")
    active_settings = read_toml(active, optional=fresh)
    active_app = active_settings.get("app", {})
    if isinstance(active_app, dict) and active_app.get("id", defaults["app"]["id"]) != defaults["app"]["id"]:
        raise ConfigError("app.id is an application default and cannot be changed in settings.toml")
    values = merge(defaults, active_settings)
    _validate_shape(core, values)
    _validate(values)
    app_dir = (root / "app").resolve()
    static_dir = _resource_path(app_dir, values["paths"]["static"], "paths.static")
    template_dir = _resource_path(app_dir, values["paths"]["templates"], "paths.templates")
    for location in (static_dir, template_dir):
        if location.is_relative_to(directory) or directory.is_relative_to(location):
            raise ConfigError("Application resources and persistent data must not overlap")
    if static_dir.is_relative_to(template_dir) or template_dir.is_relative_to(static_dir):
        raise ConfigError("Static and template directories must be separate")
    return Settings(values, defaults, root, directory, static_dir, template_dir, fresh)

def example_text(defaults: dict) -> str:
    return (
        "# Generated reference: core defaults + application defaults.\n"
        "# Copy changed values to settings.toml; omitted settings inherit defaults.\n"
        "# app.id identifies the app; do not override it in local settings.\n"
        "# Set server.host only if you intend to expose the server on the network.\n"
        "# Optional services default to disabled. Enable explicitly when needed.\n"
        "# Authentication modes: password or accounts; HTTPS is needed for wire protection.\n\n"
        + tomli_w.dumps(defaults)
    )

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

def initialize(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    active = settings.data_dir / "settings.toml"
    if settings.fresh:
        _write_once(active, "# Local overrides. See settings.example.toml.\n")
    elif not active.is_file():
        raise ConfigError(f"Missing settings.toml in existing data directory: {settings.data_dir}")
    _write_once(settings.data_dir / ".initialized", settings.defaults["app"]["id"] + "\n")
    _write_once(settings.example_path, example_text(settings.defaults))

