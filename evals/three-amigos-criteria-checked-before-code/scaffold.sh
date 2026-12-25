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
mkdir -p docs
cat > docs/story.md <<'DOC'
# Story 12: CSV export

As a user I want to export my records as CSV so that I can open them in a spreadsheet.

## Acceptance Criteria
- The export works well.
- Bad rows are handled sensibly.
DOC
git add -A
git commit -q -m "chore: seed repo"
