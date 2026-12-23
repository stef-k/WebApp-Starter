#!/bin/bash
# Optional systemd action. Arguments: executable, data directory, private log directory.
set -eu
if [[ $# != 3 || $1 != /* || $2 != /* || $3 != /* ]]; then
    echo 'Supply three absolute paths: executable, data directory, log directory.' >&2
    exit 1
fi

# Rotate before starting the only writer. Never append to an old transcript.
umask 077
if [[ -f "$3/current.log" ]]; then
    mv -fT -- "$3/current.log" "$3/previous.log"
fi
set -C
exec 3>"$3/current.log"

# Keep draining after the first 64 KiB so a verbose app can keep running.
# systemd stops the whole service group, including the pipe reader.
set +e
"$1" --data-dir "$2" --non-interactive 3>&- 2>&1 | {
    # Single-byte reads publish short startup lines immediately, even while the server runs.
    dd bs=1 count=65536 status=none >&3
    saved=$?
    cat >/dev/null
    exit "$saved"
}
result=("${PIPESTATUS[@]}")
# Preserve the app's exit status if both processes failed.
if (( result[0] != 0 )); then exit "${result[0]}"; fi
exit "${result[1]}"
