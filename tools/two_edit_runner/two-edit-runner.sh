#!/bin/sh
exec python3 -B "$(dirname "$0")/two_edit_runner.py" "$@"
