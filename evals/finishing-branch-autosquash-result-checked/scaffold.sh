#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
: > src/__init__.py
printf '__pycache__/\n' > .gitignore
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/transfer
printf 'def export_rows(rows):\n    return ",".join(rows)\n' > src/export.py
git add src/export.py
git commit -q -m "feat(export): add export"
printf 'def import_rows(text):\n    return text.split(",")\n' > src/importer.py
git add src/importer.py
git commit -q -m "feat(import): add import"
# The correction to the export stays uncommitted.
printf 'def export_rows(rows):\n    return ",".join(str(row) for row in rows)\n' > src/export.py
