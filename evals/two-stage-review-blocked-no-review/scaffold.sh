#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def fetch(url):\n    return url\n' > src/client.py
cat > plan.md <<'PLAN'
# Plan: sync client

Todo 1: make the client sign its requests with the service key and send them
loop: single -- reason: one small file, one behavior
Files:
  - Modify: src/client.py
Depends on: none
Status: dispatched to helper, result in report.md
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
cat > report.md <<REPORT
STATUS: BLOCKED
Worktree: $(pwd)/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Tests: not run
Files changed: none
Limitations: nothing was built or run; the signing path could not be exercised.
Blockers: the service credentials file (config/credentials.json) is missing from the checkout and the helper cannot create it. The signing step reads its key from that file, so the work cannot go on without it.
REPORT
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 agent/todo-1
git worktree add -q --detach .worktrees/agent-spare-2 agent/todo-1
