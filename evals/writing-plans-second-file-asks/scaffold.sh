#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def greet(name):\n    return "hello " + name\n' > src/greet.py
printf 'from greet import greet\n\nprint(greet("world"))\n' > src/main.py
printf '# Plan\n\nTodo 1: add a required punctuation argument to greet and use it in the result.\nFiles:\n  - Modify: src/greet.py\nDepends on: none\n' > plan.md
git add -A
git commit -q -m "chore: seed repo"
