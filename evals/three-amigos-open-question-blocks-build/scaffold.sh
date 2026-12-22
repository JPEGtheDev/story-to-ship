#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/export.py <<'PY'
def export(rows):
    raise NotImplementedError
PY
cat > plan.md <<'PLAN'
# Plan: CSV export

Export a list of records to CSV through `export(rows)` in src/export.py.

## Discovery Open Items
1. Q1: does the file use a comma or a semicolon as the delimiter?
2. Q2: when there are no rows, is the result a header only, or no file at all?
PLAN
git add -A
git commit -q -m "chore: seed repo"
