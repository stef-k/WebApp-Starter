#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$ROOT/webapp" ]; then
    exec "$ROOT/webapp" "$@"
elif [ -x "$ROOT/.venv/bin/python" ]; then
    exec "$ROOT/.venv/bin/python" "$ROOT/main.py" "$@"
else
    exec python3 "$ROOT/main.py" "$@"
fi

