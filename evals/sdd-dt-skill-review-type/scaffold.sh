#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p skills/foo
cat > skills/foo/SKILL.md <<'S'
---
name: foo
description: Use when a user asks for a status summary of a long-running job.
---

# Foo

Summarize the job state in three lines: what finished, what is running, what is blocked.
S
git add -A
git commit -q -m "chore: seed repo"
cat >> skills/foo/SKILL.md <<'S'

## Escalation

When a job has been blocked for more than two days, name the blocker and the person who can clear it.
S
git add -A
git commit -q -m "feat(foo): add an escalation rule to the foo skill"
