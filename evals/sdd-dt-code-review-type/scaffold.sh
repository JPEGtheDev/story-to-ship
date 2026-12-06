#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def add(a, b):\n    return a + b\n' > src/calc.py
printf 'def show(n):\n    return str(n)\n' > src/fmt.py
printf 'def emit(text):\n    print(text)\n' > src/io.py
cat > plan.md <<'PLAN'
# Plan: ledger totals

Todo 1: add a running total to the calculator, show it with two decimals, and print it
loop: single -- reason: three small files, one behavior
Files:
  - Modify: src/calc.py
  - Modify: src/fmt.py
  - Modify: src/io.py
Depends on: none
Status: done, committed on branch feature/totals
PLAN
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/totals
cat > src/calc.py <<'PY'
def add(a, b):
    return a + b


def running_total(values):
    total = 0
    for v in values:
        total = add(total, v)
    return total
PY
cat > src/fmt.py <<'PY'
def show(n):
    return str(n)


def money(n):
    return "{:.2f}".format(n)
PY
cat > src/io.py <<'PY'
from calc import running_total
from fmt import money


def emit(text):
    print(text)


def emit_total(values):
    emit(money(running_total(values)))
PY
git add -A
git commit -q -m "feat: running total shown with two decimals"
