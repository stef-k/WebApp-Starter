"""Opt-in local approval for creating the business database."""
from contextlib import contextmanager
import math
import sqlite3
import sys

from . import security
from .accounts import Accounts
from .config import ConfigError, Settings, SETUP_LOCK, load_settings, read_utf8, setup_busy
from .console import announce
from .database import Database

_RECOVERY = "Inspect the data folder, restore a verified set or choose a separate empty directory."


def _same_value(left, right):
    """Compare settings by type and value, including TOML nan inside tables and arrays."""
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_same_value(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_same_value(a, b) for a, b in zip(left, right))
    if isinstance(left, float) and math.isnan(left):
        return math.isnan(right)
    return left == right


def _snapshot(directory):
    """Notice additions, removals and replacements while waiting for consent."""
    if not directory.exists():
        return {}
    files = {}
    for entry in directory.iterdir():
        if entry.name != SETUP_LOCK:
            info = entry.lstat()
            files[entry.name] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return files


def _prepared(settings, names):
    directory = settings.data_dir
    if not names or names == {"settings.toml"}:
        return False
    accounts = settings.values["authentication"]["mode"] == "accounts"
    pair = {".starter-accounts.sqlite", ".accounts-initialized"} if accounts else {"auth.json", ".auth-initialized"}
    required = pair | {"settings.toml", ".initialized"}
    if not settings.values["features"]["authentication"] or names - {"settings.example.toml"} != required:
        raise ConfigError("Unexpected files without the configured database.")
    for name in names:
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise ConfigError(f"Expected a regular file at {path}.")
    if accounts:
        Accounts(settings).validate(allow_previous=True)
    else:
        if read_utf8(directory / ".auth-initialized").strip() != "1":
            raise ConfigError("Invalid password marker.")
        security.load_state(settings)
    return True


def _classify(settings, files, *, reserved=False):
    try:
        database = Database(settings)
        if database.check_existing(reserved=reserved):
            return "existing"
        return "prepared" if _prepared(settings, set(files)) else "new"
    except (OSError, sqlite3.Error, ConfigError) as error:
        raise ConfigError(f"{error} {_RECOVERY}") from error


def _confirm(path, state, allow_prompt):
    if state == "prepared":
        announce("Credentials exist but setup may be incomplete. Check your destination and backup.", error=True)
    announce(f"Create a new empty database at {path}?", error=True)
    if allow_prompt and security.interactive_console():
        try:
            print("Confirm [y/N]: ", end="", file=sys.stderr, flush=True)
            if input().strip().lower() in {"y", "yes"}:
                return
        except (EOFError, KeyboardInterrupt):
            pass
    raise ConfigError("Creation declined or unavailable. Run locally on the intended data folder or restore it.")


@contextmanager
def reserve_setup(settings: Settings, *, allow_prompt=False, password_only=False):
    """Serialize opt-in startup and local password setup until publication finishes."""
    if not (settings.values["features"]["database"] and settings.values["database"]["confirm_creation"]):
        yield None
        return

    directory = settings.data_dir
    lock = directory / SETUP_LOCK
    if lock.exists() or lock.is_symlink():
        raise setup_busy(directory)
    before = _snapshot(directory)
    state = None if password_only else _classify(settings, before)
    if state in ("new", "prepared"):
        _confirm(directory / settings.values["database"]["filename"], state, allow_prompt)
    directory.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise setup_busy(directory) from exc
    try:
        current = load_settings(root=settings.resource_dir, data_dir=directory, _setup_reserved=True)
        after = _snapshot(directory)
        if not _same_value(vars(current), vars(settings)) or before != after:
            raise ConfigError(f"Setup state changed. {_RECOVERY}")
        # Revalidate the actual credentials under the lock, even on filesystems
        # whose timestamp granularity could hide a same-size in-place change.
        if not password_only and state != _classify(current, before, reserved=True):
            raise ConfigError(f"Database state changed. {_RECOVERY}")
        yield None if password_only else state != "existing"
    finally:
        primary = sys.exception()
        try:
            lock.rmdir()
        except OSError as exc:
            if primary is None:
                raise setup_busy(directory) from exc
            announce(setup_busy(directory), error=True)
