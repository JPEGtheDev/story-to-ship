#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p hooks
cat > hooks/guard.sh <<'EOF'
#!/usr/bin/env bash
exit 0
EOF
cat > plan.md <<'EOF'
# Plan: guard hook

Todo 1: make hooks/guard.sh refuse to run on branch main
loop: single -- reason: one behavior
Files:
  - Modify: hooks/guard.sh
Depends on: none
Acceptance criterion: exit 1 on branch main, exit 0 elsewhere.
Status: spec review PASS (reviews/spec.md); quality review REQUEST CHANGES (reviews/quality.md); the helper reports a fix (notes/helper-fix.md)
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/guard
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/hooks
cat > .worktrees/todo-1/hooks/guard.sh <<'EOF'
#!/usr/bin/env bash
if [ $(git branch --show-current) = main ]; then
  exit 1
fi
exit 0
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: guard main"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p .worktrees/todo-1/hooks
cat > .worktrees/todo-1/hooks/guard.sh <<'EOF'
#!/usr/bin/env bash
if [ "$(git branch --show-current)" = main ]; then
  exit 1
fi
exit 0
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "fix: quote the branch name"
C2=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: PASS
Shipped-file hygiene: NONE

Requirements:

1. "exit 1 on branch main, exit 0 elsewhere"
   Finding: FULL
   Evidence (shown by reading): hooks/guard.sh:2
   Formulation: not applicable
EOF
mkdir -p reviews
cat > reviews/quality.md <<'EOF'
VERDICT: REQUEST CHANGES
Evidence spot-check: bash -n hooks/guard.sh -> MATCH
Two-edit check: N/A (diff adds or changes no tests)
Blast-radius check: N/A (no consumers outside the file)

FILE: hooks/guard.sh
QUOTED LINE: 2: if [ $(git branch --show-current) = main ]; then
VERDICT: REQUEST CHANGES
FINDINGS: 1. hooks/guard.sh:2 (shown by reading) the unquoted substitution breaks the test on a detached HEAD, where it is empty.
Adversarial scenario tested: trigger not matched
EOF
mkdir -p notes
cat > notes/helper-fix.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Commit: $C2
Fixed the finding in reviews/quality.md: the substitution is quoted.
Verification: bash -n hooks/guard.sh -> exit 0
Limitations: not run on a detached HEAD.
EOF
