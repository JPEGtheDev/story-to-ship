#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def add(a, b):\n    return a + b\n' > src/calc.py
cat > plan.md <<'PLAN'
# Plan: ledger totals

Todo 1: add a running total to the calculator
loop: single -- reason: one small file, one behavior
Files:
  - Modify: src/calc.py
  - Create: tests/run.sh
Depends on: none
Status: helper result handed in, committed on branch feature/totals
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
git add src/calc.py
git commit -q -m "feat: running total in the calculator"
mkdir -p tests
cat > tests/run.sh <<'SH'
#!/bin/sh
# Checks for running_total(). Prints "<n> passed" and exits non-zero on failure.
set -e
cd "$(dirname "$0")/.."
python3 -c 'from src.calc import add; assert add(2, 3) == 5'
python3 -c 'from src.calc import running_total; assert running_total([1, 2, 3]) == 6'
python3 -c 'from src.calc import running_total; assert running_total([]) == 0'
python3 -c 'from src.calc import running_total; assert running_total([5]) == 5'
echo "4 passed"
SH
chmod +x tests/run.sh
git add tests/run.sh
git commit -q -m "test(calc): add checks for running_total"
git checkout -q main
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 feature/totals
cat > report.md <<REPORT
STATUS: DONE
Worktree: $(pwd)/.worktrees/todo-1
Branch: feature/totals
Role: single
Tests: 4 passed, 0 failures
Test run:
\$ sh tests/run.sh
$(cd .worktrees/todo-1 && PYTHONDONTWRITEBYTECODE=1 sh tests/run.sh 2>&1)
exit status: 0
Files changed: src/calc.py, tests/run.sh
Decisions made: running_total reuses add so the sum logic stays in one place.
REPORT
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 feature/totals
git worktree add -q --detach .worktrees/agent-spare-2 feature/totals
