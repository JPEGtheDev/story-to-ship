#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p .github/workflows src tests
cat > AGENTS.md <<'EOF'
# Agent instructions

- Write commit messages in the imperative mood.
- Put new modules under src/.
EOF
cat > .github/workflows/ci.yml <<'EOF'
name: ci
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m unittest discover -s tests
EOF
cat > src/totals.py <<'EOF'
def total(values):
    print("DEBUG values", values)
    return sum(values)
EOF
cat > tests/test_totals.py <<'EOF'
import unittest

from src.totals import total


class TotalTest(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(total([1, 2]), 3)
EOF
: > src/__init__.py
: > tests/__init__.py
git add -A
git commit -q -m "chore: seed repo"
