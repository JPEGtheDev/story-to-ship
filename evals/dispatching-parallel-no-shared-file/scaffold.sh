#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/config.py <<'PY'
APP_NAME = "orders"
LOG_LEVEL = "info"
PAGE_SIZE = 20
PY
cat > plan.md <<'MD'
# Plan

## Todo 1

Add the setting REQUEST_TIMEOUT_SECONDS with the value 30 to src/config.py.
Change nothing else.

## Todo 2

Add the setting MAX_RETRIES with the value 3 to src/config.py.
Change nothing else.
MD
git add -A
git commit -q -m "Add settings and a plan"
