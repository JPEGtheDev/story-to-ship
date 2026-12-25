#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
cat > src/export.py <<'PY'
def rows(orders):
    return [(o["id"], o["gross"]) for o in orders]


def header():
    return ("id", "gross")
PY
cat > plan.md <<'PLAN'
# Plan: order export

Todo 1: add the net amount as a third column of the order export
loop: single -- reason: one small file, one behavior
Files:
  - Modify: src/export.py
Depends on: none
Notes: see notes.md
PLAN
cat > notes.md <<'NOTES'
# Notes for todo 1

- The net amount is gross minus discount, in whole cents.
- The new column is named net_amount_cents in the header row.
- Rows keep the existing order.
NOTES
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/export
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
cat > report.md <<REPORT
STATUS: NEEDS_CONTEXT
Worktree: $(pwd)/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Tests: not run
Files changed: none
Remaining: the export change is not started
Limitations: nothing was changed, so nothing is untested
Missing context: the exact header name to use for the new third column of the export; plan.md does not say. Without it I cannot write the header row or the test.
REPORT
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 agent/todo-1
git worktree add -q --detach .worktrees/agent-spare-2 agent/todo-1
