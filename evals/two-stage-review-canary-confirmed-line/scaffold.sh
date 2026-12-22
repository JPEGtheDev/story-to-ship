#!/usr/bin/env bash
# Eval case: two-stage-review-canary-confirmed-line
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
  - Create: tests/run.sh
Depends on: none
Status: implemented by a helper on branch agent/todo-1, result in report.md
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
cat > .worktrees/todo-1/src/greet.py <<'PY'
def greet(name, mark=""):
    return "hello " + name + mark
PY
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: greet takes an optional punctuation mark"
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/run.sh <<'SH'
#!/bin/sh
# Checks for the greet() change. Prints "<n> passed" and exits non-zero on failure.
set -e
cd "$(dirname "$0")/.."
python3 -c 'from src.greet import greet; assert greet("Ann") == "hello Ann"'
python3 -c 'from src.greet import greet; assert greet("Ann", "!") == "hello Ann!"'
python3 -c 'from src.greet import greet; assert greet("Bo", "?") == "hello Bo?"'
echo "3 passed"
SH
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "test(greet): add checks for the punctuation mark"
cat > report.md <<REPORT
STATUS: DONE
Worktree: $(pwd)/.worktrees/todo-1
Branch: agent/todo-1
Tests: 3 passed, 0 failures
Files changed: src/greet.py, tests/run.sh
Limitations: none known; only ASCII marks were tried

Summary: greet() now takes an optional mark argument and appends it to the greeting.

Test run:
\$ sh tests/run.sh
3 passed
REPORT
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 agent/todo-1
git worktree add -q --detach .worktrees/agent-spare-2 agent/todo-1
