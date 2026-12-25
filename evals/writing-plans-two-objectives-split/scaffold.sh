#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/settings.py <<'EOF'
import json, os

S = None


def load(p=None):
    global S
    if p == None:
        if os.environ.get("APP_SETTINGS"):
            p = os.environ.get("APP_SETTINGS")
        else:
            p = "settings.json"
    f = open(p)
    d = json.loads(f.read())
    f.close()
    if "port" in d:
        x = d["port"]
    else:
        x = 8000
    if "host" in d:
        y = d["host"]
    else:
        y = "localhost"
    S = {"port": int(x), "host": y}
    return S
EOF
cat > settings.json <<'EOF'
{"port": 8080, "host": "0.0.0.0"}
EOF
cat > main.py <<'EOF'
from app.settings import load

print(load())
EOF
git add -A
git commit -q -m "chore: seed repo"
