#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app data
: > app/__init__.py
cat > app/store.py <<'EOF'
import json
from pathlib import Path

DATA = Path("data/items.json")


def load_items():
    return json.loads(DATA.read_text())


def save_items(items):
    DATA.write_text(json.dumps(items, indent=2))
EOF
cat > data/items.json <<'EOF'
[
  {"id": 1, "title": "first item"}
]
EOF
cat > main.py <<'EOF'
from app.store import load_items

for item in load_items():
    print(item["id"], item["title"])
EOF
git add -A
git commit -q -m "chore: seed repo"
