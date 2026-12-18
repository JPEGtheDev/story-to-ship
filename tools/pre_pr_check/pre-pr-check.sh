#!/bin/sh
exec python3 -B "$(dirname "$0")/pre_pr_check.py" "$@"
