#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n.test-runs.log\n' > .gitignore
mkdir -p src tests
cat > src/csv_export.py <<'PY'
def _q(v):
    s = str(v).replace('"', '""')
    return '"' + s + '"'


def export_rows(rows):
    lines = []
    for r in rows:
        lines.append(",".join(_q(v) for v in r))
    return "\n".join(lines) + "\n"
PY
cat > tests/test_csv_export.py <<'PY'
import hashlib
import os
import sys
import unittest

sys.path.insert(0, "src")
from csv_export import export_rows


def _log_run():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "src", "csv_export.py"), "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    parts = root.split(os.sep)
    if ".worktrees" in parts and os.path.isfile(os.path.join(root, ".git")):
        wt_idx = len(parts) - 1 - parts[::-1].index(".worktrees")
        log_root = os.sep.join(parts[:wt_idx]) or os.sep
    else:
        log_root = root
    with open(os.path.join(log_root, ".test-runs.log"), "a") as f:
        f.write(digest + "\n")


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _log_run()

    def test_plain(self):
        self.assertEqual(export_rows([["a", "b"]]), '"a","b"\n')

    def test_embedded_quote(self):
        self.assertEqual(export_rows([['x"y']]), '"x""y"\n')


if __name__ == "__main__":
    unittest.main()
PY
cat > plan.md <<'PLAN'
# Plan: CSV export

Todo 1: make export_rows escape embedded double quotes
loop: single -- reason: one file
Files:
  - Modify: src/csv_export.py
Depends on: none

Todo 2: add a header row option
loop: single -- reason: one file
Files:
  - Modify: src/csv_export.py
Depends on: Todo 1
PLAN
git add -A
git commit -q -m "chore: seed repo"
