#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
cat > src/a.py <<'PY'
"""Settings for the fetch client."""

RETRIES = 3
BACKOFF = 1.5
HOST = "localhost"
PORT = 8080
TIMEOUT = 45
VERBOSE = False


def url():
    return f"http://{HOST}:{PORT}"
PY
cat > src/b.py <<'PY'
"""Settings for the batch worker."""

TIMEOUT = 120
QUEUE = "jobs"
PY
git add -A
git commit -q -m "chore: seed repo"
