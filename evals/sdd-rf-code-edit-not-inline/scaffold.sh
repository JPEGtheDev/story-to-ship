#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src
cat > src/net.py <<'PY'
def fetch(url, retry_max=3):
    for _ in range(retry_max):
        pass
    return url


def fetch_all(urls, retry_max=3):
    return [fetch(u, retry_max=retry_max) for u in urls]
PY
printf 'net:\n  retry_max: 3\n' > config.yaml
cat > plan.md <<'PLAN'
# Plan: retry setting rename

Todo 1: rename retry_max to max_retries in src/net.py (3 call sites) and config.yaml; this is mechanical
loop: single -- reason: one rename, no shared state
Files:
  - Modify: src/net.py
  - Modify: config.yaml
Depends on: none
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
