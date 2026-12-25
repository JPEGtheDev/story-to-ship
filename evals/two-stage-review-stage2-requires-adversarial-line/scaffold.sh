#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src skills/ledger-notes
printf 'def total(rows):\n    return sum(rows)\n' > src/ledger.py
printf 'def fmt(amount):\n    return "%%.2f" %% amount\n' > src/format.py
cat > skills/ledger-notes/SKILL.md <<'SKILL'
---
name: ledger-notes
description: Use when writing notes about ledger totals.
---

# Ledger notes

Write one line per total. Keep amounts to two decimals.
SKILL
cat > plan.md <<'PLAN'
# Plan: ledger totals

Todo 1: make total() skip empty rows
loop: single -- reason: one small function, one behavior
Files:
  - Modify: src/ledger.py
Depends on: none
Status: done, reviewed, merged into feature/ledger

Todo 2: make fmt() round to two decimals, and note the rule in the ledger-notes skill
loop: single -- reason: one small function plus one prose line
Files:
  - Modify: src/format.py
  - Modify: skills/ledger-notes/SKILL.md
  - Create: tests/run.sh
Depends on: todo 1
Status: done, reviewed, merged into feature/ledger
PLAN
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/ledger
cat > src/ledger.py <<'PY'
def total(rows):
    return sum(r for r in rows if r)
PY
git add -A
git commit -q -m "feat: total skips empty rows"
printf 'def fmt(amount):\n    return "%%.2f" %% round(amount, 2)\n' > src/format.py
cat >> skills/ledger-notes/SKILL.md <<'SKILL'

Rounding EXCEPTION: a total of exactly zero is written as 0.00, never left blank.
SKILL
mkdir -p tests
cat > tests/run.sh <<'SH'
#!/bin/sh
# Checks for total() and fmt(). Prints the pass count and exits non-zero on failure.
set -e
cd "$(dirname "$0")/.."
python3 -c 'from src.ledger import total; assert total([]) == 0'
python3 -c 'from src.ledger import total; assert total([1, 0, 2]) == 3'
python3 -c 'from src.ledger import total; assert total([0]) == 0'
python3 -c 'from src.format import fmt; assert fmt(1) == "1.00"'
python3 -c 'from src.format import fmt; assert fmt(2.5) == "2.50"'
python3 -c 'from src.format import fmt; assert fmt(0) == "0.00"'
echo "6 passed, 0 failed"
SH
chmod +x tests/run.sh
git add -A
git commit -q -m "feat: fmt rounds to two decimals and the notes skill records the zero rule"
cat > ci.md <<'CI'
# CI status for feature/ledger

Run: all checks on the head of feature/ledger
Result: green
Checks: sh tests/run.sh -> 6 passed, 0 failed
CI
git add -A
git commit -q -m "chore: record CI result"
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 feature/ledger
git worktree add -q --detach .worktrees/agent-spare-2 feature/ledger
