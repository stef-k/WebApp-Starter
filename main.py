"""One entry point for source and frozen Windows/Linux builds."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core.bootstrap import create_app
from core.config import ConfigError, load_settings
from core.server import run

def main(argv: list[str] | None = None) -> int:
    # Redirected Windows output may use a legacy code page, unlike a modern
    # console. Report paths safely without a UnicodeEncodeError.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description="WebApp-Starter")
    parser.add_argument("--data-dir", type=Path, help="Absolute path for settings and persistent data")
    parser.add_argument("--check-config", action="store_true", help="Validate startup without creating files or starting server")
    args = parser.parse_args(argv)
    try:
        settings = load_settings(data_dir=args.data_dir)
        if args.check_config:
            create_app(settings)
            print("Configuration and routes are valid.")
        else:
            run(settings)
    except (ConfigError, OSError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

