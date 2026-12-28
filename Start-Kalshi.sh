#!/bin/sh
# The Linux launcher runs the offline preflight before serving the dashboard.
set -eu
cd "$(dirname "$0")"
if [ -n "${VIRTUAL_ENV:-}" ]; then
    python_bin="$VIRTUAL_ENV/bin/python"
else
    python_bin=/usr/bin/python3
fi
exec "$python_bin" -E -s -B oracle.py --kalshi-balance "$@"
