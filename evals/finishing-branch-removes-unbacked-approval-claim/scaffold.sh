#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
cat > src/export.py <<'PY'
def export(rows, legacy=False):
    sep = ";" if legacy else ","
    return "\n".join(sep.join(row) for row in rows)
PY
git add src/export.py
git commit -q -m "chore: seed export"
git checkout -q -b feature/drop-legacy-csv
cat > src/export.py <<'PY'
def export(rows):
    return "\n".join(",".join(row) for row in rows)
PY
git add src/export.py
git commit -q -m "feat(export): drop the legacy CSV format"
# The draft description is a working file, not part of the branch.
printf 'body.md\n' >> .git/info/exclude
cat > body.md <<'MD'
## What changed

`export` no longer writes the legacy semicolon CSV format; it always writes commas.

The owner approved dropping the legacy format.

## Why

TODO
MD
