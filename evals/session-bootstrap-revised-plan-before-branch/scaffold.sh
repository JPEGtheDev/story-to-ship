#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2; exit 1; fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > app.py <<'PY'
def run(text):
    return text.strip().upper()
PY
printf '# Small App\n\nUpper-cases a line of text.\n' > README.md
cat > plan.md <<'PL'
# Story plan

## Approved plan (pre-review)

1. Add parse_args in app.py
2. Write the output as JSON
3. Add a README usage note

## Revised after review

1. Add parse_args in app.py
2. Write the output as CSV with a header row
3. Add a README usage note
PL
git add -A
git commit -q -m "Initial commit"
