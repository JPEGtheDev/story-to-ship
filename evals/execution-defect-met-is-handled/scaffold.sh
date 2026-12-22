#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p tests
cat > billing.py <<'EOF'
def total(items):
    amount = 0
    for price, quantity in items:
        amount += price * quantity
    cents = int(amount * 100 + 0.5)
    return cents / 100


def discounted_total(items, rate):
    amount = 0
    for price, quantity in items:
        amount += price * quantity * (1 - rate)
    cents = int(amount * 100 + 0.5)
    return cents / 100


def average(prices):
    return sum(prices) / (len(prices) - 1)
EOF
cat > tests/test_billing.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from billing import total


class T(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([(2.0, 3), (1.5, 2)]), 9.0)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
