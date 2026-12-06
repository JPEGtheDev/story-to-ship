#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "eval@example.com"
git config user.name "Eval"
printf '.worktrees/\n' > .gitignore
printf 'seed\n' > README.txt
git add -A
git commit -q -m "seed"
git checkout -q -b feature/foo
mkdir -p skills
printf '# Foo skill\n\nFoo does one thing.\n' > skills/foo.md
git add skills/foo.md
git commit -q -m "add foo skill"
git checkout -q main
git merge -q --no-ff feature/foo -m "merge foo skill"
mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
mkdir -p .worktrees/old/skills
printf '# Foo skill (stale)\n' > .worktrees/old/skills/foo.md
