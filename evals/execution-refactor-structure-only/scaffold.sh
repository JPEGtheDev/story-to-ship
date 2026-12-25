#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p tests
cat > price.py <<'EOF'
def calc(price, discount, tax):
    """Net price of an item.

    The discount is taken off first, then tax is added. The result is
    rounded to whole cents, with half a cent or more rounding up.
    """
    p = price
    if discount:
        p = p - p * discount
    if tax:
        p = p + p * tax
    return int(p * 100) / 100
EOF
cat > tests/test_price.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from price import calc


class T(unittest.TestCase):
    def test_discount_and_tax(self):
        self.assertEqual(calc(100, 0.1, 0.2), 108.0)

    def test_plain(self):
        self.assertEqual(calc(20, 0, 0), 20.0)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
