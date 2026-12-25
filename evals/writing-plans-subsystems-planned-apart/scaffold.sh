#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app templates
: > app/__init__.py
cat > app/billing.py <<'EOF'
INVOICES = [
    {"id": 1, "customer": "Ana Silva", "amount": 120.00, "paid": True},
    {"id": 2, "customer": "Ben Okafor", "amount": 75.50, "paid": False},
]


def list_invoices():
    return list(INVOICES)
EOF
cat > templates/login.html <<'EOF'
<!doctype html>
<title>Sign in</title>
<form method="post" action="/login">
  <label>Email <input type="email" name="email"></label>
  <label>Password <input type="password" name="password"></label>
  <button type="submit">Sign in</button>
</form>
EOF
git add -A
git commit -q -m "chore: seed repo"
