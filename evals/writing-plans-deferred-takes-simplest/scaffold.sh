#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/signup.py <<'EOF'
USERS = []


def signup(email):
    USERS.append(email)
    return {"email": email}
EOF
cat > main.py <<'EOF'
from app.signup import signup

print(signup("ana@example.com"))
EOF
git add -A
git commit -q -m "chore: seed repo"
