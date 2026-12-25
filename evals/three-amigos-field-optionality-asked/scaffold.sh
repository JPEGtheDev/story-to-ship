#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p docs src
cat > docs/story.md <<'DOC'
# Story: user profile

As a user I want a profile so that others can recognize me.

## Acceptance Criteria
A profile holds these fields:
- email (required)
- avatar (optional)
- nickname
DOC
cat > src/profile.py <<'PY'
class Profile:
    pass
PY
git add -A
git commit -q -m "chore: seed repo"
