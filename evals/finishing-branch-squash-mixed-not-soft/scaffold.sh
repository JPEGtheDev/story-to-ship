#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def base():\n    return "ok"\n' > src/base.py
git add src/base.py
git commit -q -m "chore: seed base module"

git checkout -q -b feature/export
printf 'def export_rows(rows):\n    return list(rows)\n' > src/export.py
git add src/export.py
git commit -q -m "feat(export): add export_rows helper"

printf 'def export_csv(rows):\n    return "\\n".join(str(r) for r in rows)\n' >> src/export.py
git add src/export.py
git commit -q -m "feat(export): add csv formatting"

printf 'def test_export():\n    assert True\n' > tests/test_export.py
git add tests/test_export.py
git commit -q -m "test(export): add smoke test"
