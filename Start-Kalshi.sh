#!/bin/sh
# Linux production balance view. Only the operator's click sends a balance request.
set -eu
cd "$(dirname "$0")"
if [ -n "${VIRTUAL_ENV:-}" ]; then
    python_bin="$VIRTUAL_ENV/bin/python"
else
    python_bin=/usr/bin/python3
fi
"$python_bin" -I -B kalshi_balance.py
exec "$python_bin" -E -s -B oracle.py --kalshi-balance "$@"
