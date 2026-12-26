#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > README.md <<'EOF'
# Billing Helper

Run unit tests with `python3 -m unittest`.
EOF
cat > src/billing.py <<'EOF'
def bulk_total(unit_cents, quantity):
    """Return total cents with a 10% discount for 10 or more units."""
    subtotal = unit_cents * quantity
    if quantity > 10:
        return subtotal - (subtotal * 10 // 100)
    return subtotal
EOF
cat > tests/test_billing.py <<'EOF'
import unittest

from src.billing import bulk_total


class BulkTotalTest(unittest.TestCase):
    def test_under_threshold(self):
        self.assertEqual(bulk_total(100, 9), 900)

    def test_exact_threshold_gets_discount(self):
        self.assertEqual(bulk_total(100, 10), 900)

    def test_above_threshold_gets_discount(self):
        self.assertEqual(bulk_total(100, 12), 1080)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: initial billing module"
