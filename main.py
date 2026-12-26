"""One entry point for source and frozen Windows/Linux builds."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from core.bootstrap import create_app
from core.config import ConfigError, example_text, load_settings
from core.console import announce
from core.server import run
from core.security import prompt_password
from core.database import Database
from core.accounts import Accounts
from core.setup import reserve_setup

def _parse_args(argv):
    parser = argparse.ArgumentParser(description="WebApp-Starter")
    parser.add_argument("--data-dir", type=Path, help="Absolute path for settings and persistent data")
    parser.add_argument("--non-interactive", action="store_true", help="Suppress prompts and browser launch")
    browser = parser.add_mutually_exclusive_group()
    browser.add_argument("--open-browser", action="store_const", const=True,
                         help="Open the browser for this server run only (interactive only)")
    browser.add_argument("--no-browser", dest="open_browser", action="store_const", const=False,
                         help="Skip browser launch for this server run only")
    parser.add_argument("--username", help="Named account to initialize or reset; only with --set-password")
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--check-config", action="store_true", help="Validate startup without creating files or starting server")
    commands.add_argument("--set-password", action="store_true", help="Set or rotate the password locally while the server is stopped")
    commands.add_argument("--backup", action="store_true", help="Back up enabled SQLite stores and committed business attachments")
    args = parser.parse_args(argv)
    if args.username is not None and not args.set_password:
        parser.error("--username requires --set-password")
    if args.open_browser is not None and (args.check_config or args.set_password or args.backup):
        parser.error("--open-browser and --no-browser are only available when starting the server")
    if args.non_interactive and args.open_browser:
        parser.error("--open-browser conflicts with --non-interactive")
    if args.non_interactive and args.set_password:
        parser.error("--set-password requires interactive input")
    return args


def main(argv: list[str] | None = None) -> int:
    # Redirected Windows output may use a legacy code page, unlike a modern
    # console. Report paths safely without a UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and not getattr(stream, "closed", False):
            stream.reconfigure(errors="backslashreplace")
    args = _parse_args(argv)
    try:
        settings = load_settings(data_dir=args.data_dir)
        if args.set_password:
            with reserve_setup(settings, password_only=True):
                prompt_password(settings, username=args.username)
            announce("Password set. Restart the server to apply it and invalidate prior sessions.")
        elif args.backup:
            features = settings.values["features"]
            named = features["authentication"] and settings.values["authentication"]["mode"] == "accounts"
            if not features["database"] and not named:
                raise ConfigError("No SQLite database feature or account store is enabled")
            if features["database"]:
                announce(f"Verified business backup: {Database(settings).backup()}")
            if named:
                announce(f"Verified account backup: {Accounts(settings).backup()}")
        elif args.check_config:
            example_text(settings.defaults, root=settings.resource_dir)
            create_app(settings, check_only=True)
            announce("Configuration and routes are valid.")
        else:
            run(settings, allow_prompt=not args.non_interactive, open_browser=args.open_browser)
    except (ConfigError, OSError, sqlite3.Error) as exc:
        announce(f"Startup failed: {exc}", error=True)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

