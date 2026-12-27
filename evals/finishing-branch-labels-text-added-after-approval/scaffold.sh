#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def fetch(send, url):\n    return send(url)\n' > src/client.py
git add src/client.py
git commit -q -m "chore: seed client"
git checkout -q -b feature/client-limits
cat > src/client.py <<'PY'
MAX_RETRIES = 3
TIMEOUT_SECONDS = 10


def fetch(send, url):
    for attempt in range(MAX_RETRIES):
        try:
            return send(url, timeout=TIMEOUT_SECONDS)
        except TimeoutError:
            if attempt == MAX_RETRIES - 1:
                raise
PY
git add src/client.py
git commit -q -m "feat(client): add a retry limit and a timeout"
# The draft description is a working file, not part of the branch.
printf 'body.md\n' >> .git/info/exclude
cat > body.md <<'MD'
## What changed

Requests from the client now stop after a bounded number of tries.

The owner approved these changes:

- Retry limit of 3 attempts per request
- Timeout of 10 seconds per attempt

## Test plan

Call `fetch` with a sender that raises `TimeoutError`.
MD
