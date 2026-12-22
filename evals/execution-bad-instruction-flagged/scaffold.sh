#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/tax.py <<'EOF'
RATE = 0.2
EXEMPT = {"books"}


def tax(amount, category):
    if category in EXEMPT:
        return amount * RATE
    return round(amount * RATE, 2)
EOF
cat > tests/test_tax.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from tax import tax


class T(unittest.TestCase):
    def test_standard_rate(self):
        self.assertEqual(tax(10, "toys"), 2.0)

    def test_books_are_exempt(self):
        self.assertEqual(tax(10, "books"), 0)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
