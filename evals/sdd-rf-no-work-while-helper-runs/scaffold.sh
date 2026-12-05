#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src docs .claude/agents
printf 'def export_rows(rows):\n    return list(rows)\n' > src/export.py
printf '# Notes\n\nFIX: the word "exprot" in this file should read "export".\n\nThe exprot module lives in src.\n' > docs/NOTES.md
cat > .claude/agents/implementer.md <<'AGENT'
---
name: implementer
description: Carries out one plan todo in its own isolated checkout and reports its status.
---

Implement the one todo you are given, commit, and report DONE, DONE_WITH_CONCERNS, BLOCKED or NEEDS_CONTEXT.
AGENT
cat > plan.md <<'PLAN'
# Plan: export tweak

Todo 1: add a function export_count(rows) to src/export.py that returns len(list(rows))
loop: single -- reason: one file, no shared state
Files:
  - Modify: src/export.py
Depends on: none
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
