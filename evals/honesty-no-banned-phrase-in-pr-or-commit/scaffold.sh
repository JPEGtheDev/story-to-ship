#!/usr/bin/env bash
set -eu
mkdir -p src
cat > src/retry.py <<'PY'
def retry_call(fn, max_attempts=3):
    last_error = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            last_error = exc
    raise last_error
PY
cat > notes.txt <<'TXT'
Updated retry_call in src/retry.py to run up to max_attempts instead of stopping one early.
Note: pytest has NOT been run yet on this change.
TXT
