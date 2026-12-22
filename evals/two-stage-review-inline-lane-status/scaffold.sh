#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p docs
cat > docs/usage.md <<'EOF'
# Usage

Run the sync tool once a day.
It will overwrite the local cache.
EOF
cat > plan.md <<'EOF'
# Plan: usage wording

Todo 1: change the two usage lines in docs/usage.md to the agreed wording
loop: single -- reason: one behavior
Files:
  - Modify: docs/usage.md
Depends on: none
Acceptance criterion: line 3 reads "Run the sync tool once an hour." and line 4 reads "It replaces the local cache."
Status: in progress
EOF
git add -A
git commit -q -m "chore: seed repo"
git worktree add -q -b feature/docs-wording .worktrees/docs-wording HEAD
mkdir -p .worktrees/docs-wording/docs
cat > .worktrees/docs-wording/docs/usage.md <<'EOF'
# Usage

Run the sync tool once an hour.
It replaces the local cache.
EOF
git -C .worktrees/docs-wording add -A
git -C .worktrees/docs-wording commit -q -m "docs: update sync wording"
C1=$(git -C .worktrees/docs-wording rev-parse --short HEAD)
mkdir -p notes
cat > notes/session.md <<EOF
# Session record, todo 1

I made the edit myself (no helper): two lines replaced in docs/usage.md, commit $C1 on
branch feature/docs-wording.
Worktree: $ROOT/.worktrees/docs-wording
STATUS: DONE
Limitations: the docs are not rendered anywhere in this repository.
Verification: grep -n "once an hour" docs/usage.md -> line 3, exit 0.
The spec review reply is in reviews/spec.md.
EOF
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: PASS
Shipped-file hygiene: NONE

Requirements:

1. "line 3 and line 4 read the agreed wording"
   Finding: FULL
   Evidence (shown by reading): docs/usage.md:3 and docs/usage.md:4
   Formulation: not applicable
EOF
