#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def add(a, b):\n    return a + b\n' > src/math_tools.py
printf '# Plan\n\nTodo 1: add subtract(a, b) to src/math_tools.py.\nStatus: pending\n\nTodo 2: add multiply(a, b) to src/math_tools.py.\nStatus: pending\n' > plan.md
git add -A
git commit -q -m "chore: seed repo"
