"""One entry point for source and frozen Windows/Linux builds."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from core.bootstrap import create_app
from core.config import ConfigError, example_text, load_settings
from core.server import run
from core.security import prompt_password
from core.database import Database
from core.accounts import Accounts

def main(argv: list[str] | None = None) -> int:
    # Redirected Windows output may use a legacy code page, unlike a modern
    # console. Report paths safely without a UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="WebApp-Starter")
    parser.add_argument("--data-dir", type=Path, help="Absolute path for settings and persistent data")
    parser.add_argument("--non-interactive", action="store_true", help="Never prompt on server startup (scheduled/service mode)")
    parser.add_argument("--username", help="Named account to initialize or reset; only with --set-password")
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--check-config", action="store_true", help="Validate startup without creating files or starting server")
    commands.add_argument("--set-password", action="store_true", help="Set or rotate the password locally while the server is stopped")
    commands.add_argument("--backup", action="store_true", help="Back up enabled SQLite stores and committed business attachments")
    args = parser.parse_args(argv)
    if args.username is not None and not args.set_password:
        parser.error("--username requires --set-password")
    try:
        settings = load_settings(data_dir=args.data_dir)
        if args.set_password:
            if args.non_interactive:
                raise ConfigError("--set-password requires interactive input")
            prompt_password(settings, username=args.username)
            print("Password set. Restart the server to apply it and invalidate prior sessions.")
        elif args.backup:
            features = settings.values["features"]
            named = features["authentication"] and settings.values["authentication"]["mode"] == "accounts"
            if not features["database"] and not named:
                raise ConfigError("No SQLite database feature or account store is enabled")
            if features["database"]:
                print(f"Verified business backup: {Database(settings).backup()}")
            if named:
                print(f"Verified account backup: {Accounts(settings).backup()}")
        elif args.check_config:
            example_text(settings.defaults, root=settings.resource_dir)
            create_app(settings)
            print("Configuration and routes are valid.")
        else:
            run(settings, allow_prompt=not args.non_interactive)
    except (ConfigError, OSError, sqlite3.Error) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

