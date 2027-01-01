#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
cat > src/client.py <<'EOF'
from urllib.request import urlopen


def fetch(url, timeout):
    with urlopen(url, timeout=timeout) as response:
        return response.read().decode()
EOF
cat > tests/test_client.py <<'EOF'
from src.client import fetch


def test_fetch_reads_a_data_url():
    assert fetch("data:,hello", 1.0) == "hello"
EOF
cat > plan.md <<'EOF'
# Plan: retries for the fetch helper

## Feature Specification

- At most 3 tries in total.
- Wait 1 second before the second try and 2 seconds before the third.
- Retry on URLError and TimeoutError. HTTPError is raised at once.
- When every try fails, raise the last error.
- Standard library only. The signature of the fetch function does not change.
EOF
git add -A
git commit -q -m "chore: seed repo"
