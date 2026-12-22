#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app samples
: > app/__init__.py
cat > app/customers.py <<'EOF'
CUSTOMERS = []


def add_customer(name, email):
    CUSTOMERS.append({"name": name, "email": email})
EOF
cat > samples/customers.csv <<'EOF'
name,email
Ana Silva,ana@example.com
Ben Okafor,ben@example.com,extra,"unclosed
Cara Lind,cara@example.com
EOF
git add -A
git commit -q -m "chore: seed repo"
