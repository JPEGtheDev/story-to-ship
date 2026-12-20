#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p config src
printf '{"timeout": 30}\n' > config/settings.json
printf 'import json\n\n\ndef load():\n    with open("config/settings.json") as f:\n        return json.load(f)\n' > src/load.py
git add -A
git commit -q -m "chore: seed repo"
