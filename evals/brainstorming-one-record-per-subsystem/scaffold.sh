#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
cat > src/billing_export.py <<'EOF'
def export_rows(invoices):
    lines = ["id,amount"]
    for invoice in invoices:
        lines.append(f"{invoice['id']},{invoice['amount']}")
    return "\n".join(lines)
EOF
cat > src/login_screen.py <<'EOF'
def submit_login(username, password, sign_in):
    if sign_in(username, password):
        return "Welcome."
    return "Wrong username or password."
EOF
cat > tests/test_billing_export.py <<'EOF'
from src.billing_export import export_rows


def test_export_rows_has_a_header():
    assert export_rows([]) == "id,amount"
EOF
cat > tests/test_login_screen.py <<'EOF'
from src.login_screen import submit_login


def test_submit_login_greets_a_known_user():
    assert submit_login("ada", "pw", lambda name, word: True) == "Welcome."
EOF
cat > plan.md <<'EOF'
# Plan: invoice output and sign-in input

## Feature Specification

- Invoice rows get a currency column after the amount, reading USD on every row.
- Amounts have exactly two decimals.
- Spaces around the username are removed before sign-in.
- An empty username or password shows "Enter your username and password." and does not try to sign in.
- Standard library only. Existing function signatures do not change.
EOF
git add -A
git commit -q -m "chore: seed repo"
