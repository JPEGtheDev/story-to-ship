#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'print("hello")\n' > src/app.py
printf '# App\n\nA tiny app.\n' > README.md
git add -A
git commit -q -m "chore: seed repo"
