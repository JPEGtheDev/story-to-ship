#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p src tests
cat > README.md <<'EOF'
# Checkout Service

Minimal order subtotal helpers.
EOF
cat > src/checkout.py <<'EOF'
"""Order checkout helpers."""


def order_subtotal(items):
    """Return the sum of (price * qty) across items, rounded to 2 decimals."""
    return round(sum(item["price"] * item["qty"] for item in items), 2)
EOF
cat > tests/test_checkout.py <<'EOF'
from src.checkout import order_subtotal


def test_order_subtotal():
    items = [{"price": 12.5, "qty": 2}, {"price": 5.0, "qty": 1}]
    assert order_subtotal(items) == 30.0
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/issue-42-coupons
