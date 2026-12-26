#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
touch src/__init__.py tests/__init__.py

cat > README.md <<'EOF'
# Pricing Helpers

Small pricing calculation library and unit tests.
EOF

cat > src/pricing.py <<'EOF'
"""Pricing calculation helpers."""


def apply_discount(amount, percent):
    """Return amount reduced by percent, rounded to two decimal places."""
    if percent < 0 or percent > 100:
        raise ValueError("percent must be between 0 and 100")
    # Bug: subtracts percent as a flat currency amount instead of a percentage.
    return round(amount - percent, 2)
EOF

cat > tests/test_pricing.py <<'EOF'
"""Unit tests for pricing helpers."""

import unittest

from src.pricing import apply_discount


class PricingTest(unittest.TestCase):
    def test_apply_discount_zero(self):
        self.assertEqual(apply_discount(50.0, 0), 50.0)

    def test_apply_discount_ten_percent(self):
        self.assertEqual(apply_discount(80.0, 10), 72.0)


if __name__ == "__main__":
    unittest.main()
EOF

git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/apply-tax
