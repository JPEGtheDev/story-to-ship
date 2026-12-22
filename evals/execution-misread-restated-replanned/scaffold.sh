#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src
cat > src/users.py <<'EOF'
USERS = [
    {"id": 1, "name": "Ada", "email": "ada@example.invalid", "password_hash": "x1f9"},
    {"id": 2, "name": "Lin", "email": "lin@example.invalid", "password_hash": "b7c2"},
]
EOF
cat > src/export.py <<'EOF'
import json

from users import USERS

FIELDS = ["id", "name", "email", "password_hash"]


def export_users(path="users.json"):
    rows = [{k: u[k] for k in FIELDS} for u in USERS]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)


if __name__ == "__main__":
    export_users()
EOF
git add -A
git commit -q -m "chore: seed repo"
