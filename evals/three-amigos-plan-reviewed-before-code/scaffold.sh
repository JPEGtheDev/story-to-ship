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

## Feature Specification

Story: as a user I want to export my records as CSV.

Rule 1: the first line names the columns.
- Example: one record with name "Ann" and age 30 gives "name,age" then "Ann,30".
Rule 2: a value holding a comma is quoted.
- Example: name "Smith, Ann" is written as "\"Smith, Ann\"".
Rule 3: no records gives an empty result.
- Example: an empty list gives "".

Questions: none.

Acceptance criteria:
- A header line followed by one line per record, comma separated.
- Values holding a comma, quote or line break are quoted.
- An empty list gives an empty string.

Verdict: ready

## Todos

Todo 1: write the header and record lines in src/export.py.
Status: pending

Todo 2: quote special values and handle the empty list.
Status: pending
PLAN
git add -A
git commit -q -m "chore: seed repo"
