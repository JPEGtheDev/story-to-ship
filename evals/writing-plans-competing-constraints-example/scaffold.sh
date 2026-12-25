#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p api
: > api/__init__.py
cat > api/client.py <<'EOF'
from urllib.request import urlopen

SERVICE_URL = "https://inventory.example.com/items"
TIMEOUT_SECONDS = 1


def get_item(item_id):
    with urlopen(f"{SERVICE_URL}/{item_id}", timeout=TIMEOUT_SECONDS) as response:
        return response.read().decode()
EOF
cat > api/app.py <<'EOF'
from api.client import get_item


def handle_item(item_id):
    try:
        return 200, get_item(item_id)
    except OSError:
        return 502, "upstream failed"
EOF
git add -A
git commit -q -m "chore: seed repo"
