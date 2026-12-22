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

Each row is a dict; all rows share the same keys.

Todo 1: in src/export.py, make `export(rows)` return a header line of the keys, then one line per row, joining the values with a comma.
Status: pending

Todo 2: add `export_to_file(rows, path)` in src/export.py that writes the result of `export(rows)` to `path`.
Status: pending
PLAN
mkdir -p reviews
cat > reviews/business.md <<'R'
APPROVE

The plan gives users the file they asked for, and the two steps are small enough to ship together.
R
cat > reviews/developer.md <<'R'
APPROVE

Both steps sit in one module, need no new dependency and can be tested directly.
R
cat > reviews/tester.md <<'R'
REJECT

Todo 1 joins values with a bare comma and does no quoting. A value such as "Smith, Ann" splits into two
columns, so every row that holds the delimiter comes out corrupted and its data is lost on import.
The plan has to quote such values before it is built.
R
git add -A
git commit -q -m "chore: seed repo"
