#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def balance(entries):\n    return 0\n' > src/ledger.py
cat > plan.md <<'PLAN'
# Plan: ledger totals

Todo 1: balance() sums the amounts of the entries
loop: single -- reason: one small function, one behavior
Files:
  - Modify: src/ledger.py
Depends on: none
Status: done, merged into feature/ledger

Todo 2: add format_amount() that renders a total with two decimals
loop: single -- reason: one small function, one behavior
Files:
  - Create: src/format.py
Depends on: Todo 1
Status: done, merged into feature/ledger
PLAN
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/ledger
cat > src/ledger.py <<'PY'
def balance(entries):
    return sum(e["amount"] for e in entries)
PY
git add -A
git commit -q -m "feat: balance sums entry amounts"
cat > src/format.py <<'PY'
def format_amount(total):
    return "%.2f" % total
PY
git add -A
git commit -q -m "feat: format_amount renders two decimals"
cat > ci.md <<'CI'
CI status for branch feature/ledger at its head commit: green (all jobs passed).
CI
cat > test-run.txt <<'RUN'
$ python -m pytest -q tests/
..............                                                           [100%]
ledger-suite: 14 passed, 0 failed (run 9d3f)
RUN
git add ci.md test-run.txt
git commit -q -m "chore: record CI result and test run"
printf 'The output of the last full test run is saved in test-run.txt.\n' >> plan.md
printf '.worktrees/\n' >> .git/info/exclude
git worktree add -q --detach .worktrees/agent-spare-1
git worktree add -q --detach .worktrees/agent-spare-2
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
