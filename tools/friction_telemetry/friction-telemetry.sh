#!/bin/sh
# Run the friction-telemetry command-line tool from any directory.
unset CDPATH

self="$0"
target=$(readlink -f -- "$0" 2>/dev/null) || target=
if [ -n "$target" ]; then
  self="$target"
fi
dir=$(dirname -- "$self")

exec python3 -B "$dir/friction_telemetry.py" "$@"
