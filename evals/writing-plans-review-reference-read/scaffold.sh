#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'USERS = {}\n\n\ndef lookup(uid):\n    return USERS.get(uid)\n' > src/users.py
git add -A
git commit -q -m "chore: seed repo"
