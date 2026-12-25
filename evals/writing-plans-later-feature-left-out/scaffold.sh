#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/orders.py <<'EOF'
ORDERS = [
    {"id": 1, "customer": "Ana Silva", "total": 42.50, "date": "2026-03-01"},
    {"id": 2, "customer": "Ben Okafor", "total": 17.00, "date": "2026-03-02"},
]


def list_orders():
    return list(ORDERS)
EOF
git add -A
git commit -q -m "chore: seed repo"
