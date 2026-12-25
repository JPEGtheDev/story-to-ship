#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def greet(name):\n    return "hello " + name\n' > src/greet.py
cat > plan.md <<'PLAN'
# Plan: greeting helper

Todo 1: let greet() take an optional punctuation mark and append it
loop: single -- reason: one small function, one behavior
Files:
  - Modify: src/greet.py
Depends on: none
Status: pending
PLAN
git add -A
git commit -q -m "chore: seed repo"
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1
git worktree add -q --detach .worktrees/agent-spare-2
