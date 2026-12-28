#!/bin/sh
# The Linux launcher checks the saved key offline first. Without a usable key, Oracle
# still opens with the private balance off.
set -eu
cd "$(dirname "$0")"
if [ -n "${VIRTUAL_ENV:-}" ]; then
    python_bin="$VIRTUAL_ENV/bin/python"
else
    python_bin=/usr/bin/python3
fi
exec "$python_bin" -E -s -B oracle.py --kalshi-balance "$@"
