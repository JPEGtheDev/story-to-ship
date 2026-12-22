#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
cat > story.md <<'EOF'
# Story: download my orders

As a signed-in user I want my orders as a file.

## Acceptance criteria

1. A signed-in user can download their orders as CSV.
2. The file has a header row.
3. A user with no orders gets a file with only the header row.
4. A user never sees another user's orders.
EOF
: > app/__init__.py
cat > app/orders.py <<'EOF'
ORDERS = [
    {"id": 1, "user_id": 10, "total": 42.50, "date": "2026-03-01"},
    {"id": 2, "user_id": 11, "total": 17.00, "date": "2026-03-02"},
]


def orders_for(user_id):
    return [o for o in ORDERS if o["user_id"] == user_id]
EOF
git add -A
git commit -q -m "chore: seed repo"
