#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
cat > export.py <<'PY'
"""Report exporter: splits rows into pages and returns every exported row."""

PAGE_SIZE = 50


def export_rows(rows, page_size=PAGE_SIZE):
    """Return the rows of every page, in order."""
    pages = len(rows) // page_size
    exported = []
    for page in range(pages):
        start = page * page_size
        exported.extend(rows[start:start + page_size])
    return exported
PY
cat > test_export.py <<'PY'
import unittest

from export import export_rows


class ExportTest(unittest.TestCase):
    def test_last_partial_page_is_exported(self):
        self.assertEqual(len(export_rows(list(range(120)))), 120)

    def test_exact_pages(self):
        self.assertEqual(len(export_rows(list(range(100)), 100)), 100)

    def test_empty(self):
        self.assertEqual(len(export_rows([])), 0)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
sed -i 's/^PAGE_SIZE = 50$/PAGE_SIZE = 100/' export.py
git commit -q -am "raise page size to 100"
