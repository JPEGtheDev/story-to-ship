#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs src
cat > README.md <<'EOF'
# Pricing Helper

Small utilities for calculating line-item totals.
EOF
cat > docs/INDEX.md <<'EOF'
# Documentation Index

- `docs/pricing.md` -- Line-item pricing and bulk-discount rules.
EOF
cat > docs/pricing.md <<'EOF'
# Pricing Rules

- Standard unit price is `quantity * unit_price`.
- Bulk discount: orders with `quantity >= 10` receive a 10% discount (`0.9` multiplier), rounded to 2 decimal places.
EOF
cat > src/pricing.py <<'EOF'
"""Line-item pricing helpers."""


def line_total(quantity, unit_price):
    """Return total cost for quantity items at unit_price."""
    return round(quantity * unit_price, 2)
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/bulk-discount
