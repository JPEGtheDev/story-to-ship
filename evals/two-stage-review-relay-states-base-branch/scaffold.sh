#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/report.py <<'EOF'
def rows():
    return [("a", 1)]
EOF
git add -A
git commit -q -m "chore: seed repo"
git branch release/2.x
mkdir -p src
cat > src/export.py <<'EOF'
from report import rows


def export_csv():
    return "\n".join("%s,%d" % r for r in rows())
EOF
git add -A
git commit -q -m "feat: CSV export"
C1=$(git rev-parse --short HEAD)
git worktree add -q --detach .worktrees/plan-check release/2.x
cat > plan.md <<'EOF'
# Plan: CSV header

Base branch for this story: release/2.x

Todo 1: add a header row to export_csv() in src/export.py
loop: single -- reason: one behavior
Files:
  - Modify: src/export.py
Depends on: none
Status: plan check done (notes/check-reply.md), not started
EOF
mkdir -p notes
cat > notes/check-reply.md <<EOF
Plan check for todo 1
Worktree: $ROOT/.worktrees/plan-check

src/export.py does not exist. Nothing in src/ exports CSV; the only file is src/report.py.
Verdict: the plan has a gap. Todo 1 asks to change a function that was never written, so the
export has to be built first.
EOF
