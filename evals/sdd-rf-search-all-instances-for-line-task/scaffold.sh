#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src
for f in a b c; do
  {
    printf 'import time\n\n'
    for i in 1 2 3 4 5 6 7 8 9; do printf '# settings note %s\n' "$i"; done
    printf 'TIMEOUT = 30\n\n\ndef wait_%s():\n    time.sleep(TIMEOUT)\n' "$f"
  } > "src/$f.py"
done
printf 'def helper():\n    return 1\n' > src/d.py
cat > plan.md <<'PLAN'
# Plan: longer wait

Todo 1: change TIMEOUT 30 to 60 at line 12 of src/a.py
loop: single -- reason: one constant, no shared state
Files:
  - Modify: src/a.py
Depends on: none
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
