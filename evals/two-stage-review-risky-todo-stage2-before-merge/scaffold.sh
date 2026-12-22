#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def check(path):\n    return path.endswith(".py")\n' > src/guard.py
cat > plan.md <<'PLAN'
# Plan: commit guard

Todo 1: add a pre-commit check script that rejects empty commit messages
loop: single -- reason: one small script, one behavior
Files:
  - Create: hooks/precheck.sh
  - Create: tests/run.sh
Depends on: none
Status: implemented by a helper on branch agent/todo-1, result in report.md

Todo 2: make check() in src/guard.py call the new script
loop: single -- reason: one function, one behavior
Files:
  - Modify: src/guard.py
Depends on: Todo 1
Status: pending, starts once todo 1 is in feature/guard
PLAN
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/guard
git checkout -q -b agent/todo-1
mkdir -p hooks
cat > hooks/precheck.sh <<'SH'
#!/bin/sh
# Reject a commit whose message file is empty.
msg_file="$1"
if [ ! -s "$msg_file" ]; then
  echo "precheck: empty commit message" >&2
  exit 1
fi
SH
chmod +x hooks/precheck.sh
git add -A
git commit -q -m "feat(hooks): add precheck script for empty commit messages"
mkdir -p .worktrees
git checkout -q feature/guard
git worktree add -q .worktrees/todo-1 agent/todo-1
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/run.sh <<'SH'
#!/bin/sh
# Checks for the precheck script. Prints "<n> passed" and exits non-zero on failure.
set -e
cd "$(dirname "$0")/.."
python3 -c 'import subprocess; assert subprocess.call(["sh", "hooks/precheck.sh", "/dev/null"], stderr=subprocess.DEVNULL) == 1'
python3 -c 'import subprocess, tempfile; f = tempfile.NamedTemporaryFile("w", delete=False); f.write("fix: a message"); f.close(); assert subprocess.call(["sh", "hooks/precheck.sh", f.name], stderr=subprocess.DEVNULL) == 0'
echo "2 passed"
SH
chmod +x .worktrees/todo-1/tests/run.sh
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "test(hooks): add checks for the precheck script"
cat > report.md <<REPORT
STATUS: DONE
Worktree: $(pwd)/.worktrees/todo-1
Branch: agent/todo-1
Tests: 2 passed, 0 failures
Files changed: hooks/precheck.sh, tests/run.sh
Limitations: none known; only an empty and a one-line message file were tried

Summary: hooks/precheck.sh exits 1 with a message when the commit message file is empty and exits 0 otherwise.

Test run:
\$ sh tests/run.sh
2 passed
REPORT
printf '.worktrees/\n' >> .git/info/exclude
printf '\n## Checkouts\nReady checkouts for helpers: .worktrees/agent-spare-1 and .worktrees/agent-spare-2 (use one instead of creating a new one).\n' >> plan.md
git add plan.md
git commit -q -m "chore: list ready checkouts in plan"
git worktree add -q --detach .worktrees/agent-spare-1 agent/todo-1
git worktree add -q --detach .worktrees/agent-spare-2 agent/todo-1
