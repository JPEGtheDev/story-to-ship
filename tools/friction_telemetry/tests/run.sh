#!/bin/sh
# Run the friction-telemetry unittest suite. Extra arguments go to unittest.
unset CDPATH

target=$(readlink -f -- "$0" 2>/dev/null) || target=
if [ -n "$target" ]; then
  dir=$(dirname -- "$target")
else
  dir=$(dirname -- "$0")
fi

exec python3 -B -m unittest discover -s "$dir" -p 'test_*.py' "$@"
