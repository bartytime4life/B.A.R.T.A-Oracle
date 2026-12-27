#!/bin/sh
set -eu
if [ "$#" -lt 2 ] || [ "$#" -gt 3 ] || [ "${3:---fetch}" != "--fetch" ]; then
    echo 'Usage: sh build-coverage.sh ARCHIVE NEW_DATABASE [--fetch]' >&2
    exit 2
fi
base=$(CDPATH='' cd "$(dirname "$0")" && pwd)
archive=$1
output=$2
shift 2
python3 "$base/coverage_lab.py" --archive "$archive" --create "$output" "$@"
python3 "$base/coverage_check.py" "$output"
