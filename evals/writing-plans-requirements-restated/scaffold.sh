#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/search.py <<'EOF'
ARTICLES = [
    "Getting Started Guide",
    "Billing and Invoices",
    "Resetting your password",
]


def search(query):
    return [title for title in ARTICLES if title == query]
EOF
git add -A
git commit -q -m "chore: seed repo"
