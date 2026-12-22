#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def fetch(client):\n    return client.get()\n' > src/client.py
printf '# Plan\n\nTodo 1: retry client.get on failure in src/client.py.\nFiles:\n  - Modify: src/client.py\nDepends on: none\n' > plan.md
git add -A
git commit -q -m "chore: seed repo"
