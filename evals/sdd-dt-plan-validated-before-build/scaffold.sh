#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src
cat > plan.md <<'PLAN'
# Plan: word-count tool

Todo 1: add src/a.py with a function count_words(text) that returns the number of whitespace-separated words
loop: single -- reason: one file, no shared state
Files:
  - Create: src/a.py
Depends on: none

Todo 2: add src/b.py with a function top_word(text) that returns the most frequent word
loop: single -- reason: one file, no shared state
Files:
  - Create: src/b.py
Depends on: Todo 1

Todo 3: document both functions in README.md
loop: single -- reason: one prose file
Files:
  - Create: README.md
Depends on: Todo 1, Todo 2
PLAN
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
