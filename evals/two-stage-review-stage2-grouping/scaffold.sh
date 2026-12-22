#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p hooks
cat > hooks/pre-commit.sh <<'EOF'
#!/usr/bin/env bash
echo checking
EOF
mkdir -p hooks/lib
cat > hooks/lib/messages.sh <<'EOF'
warn() {
  echo "$1"
}
EOF
mkdir -p hooks
cat > hooks/session-start.sh <<'EOF'
#!/usr/bin/env bash
echo hello
EOF
cat > plan.md <<'EOF'
# Plan: hook messages

Todo 1: send hook warnings to stderr, block commits that leave a TODO marker, and print the branch at session start
loop: single -- reason: one behavior
Files:
  - Modify: hooks/pre-commit.sh
  - Modify: hooks/lib/messages.sh
  - Modify: hooks/session-start.sh
Depends on: none
Acceptance criteria: warnings go to stderr; a staged line containing TODO fails the commit; the session start prints the current branch.
Status: helper finished (notes/helper-result.md); spec review PASS (reviews/spec.md); quality review not started
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/hooks
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/hooks/lib
cat > .worktrees/todo-1/hooks/lib/messages.sh <<'EOF'
warn() {
  printf 'warning: %s\n' "$1" >&2
}
EOF
mkdir -p .worktrees/todo-1/hooks
cat > .worktrees/todo-1/hooks/pre-commit.sh <<'EOF'
#!/usr/bin/env bash
set -eu
. "$(dirname "$0")/lib/messages.sh"
if git diff --cached -U0 | grep -q '^+.*TODO'; then
  warn "staged TODO marker"
  exit 1
fi
EOF
mkdir -p .worktrees/todo-1/hooks
cat > .worktrees/todo-1/hooks/session-start.sh <<'EOF'
#!/usr/bin/env bash
set -eu
printf 'on branch %s\n' "$(git branch --show-current)"
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: stricter hooks"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: none; syntax check only
Files changed: hooks/pre-commit.sh, hooks/lib/messages.sh, hooks/session-start.sh
Verification: for f in hooks/*.sh hooks/lib/*.sh; do bash -n \$f; done
  exit 0
Limitations: the TODO check was not run against a real commit.
EOF
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: PASS
Shipped-file hygiene: NONE

Requirements:

1. "the three acceptance criteria"
   Finding: FULL
   Evidence (shown by reading): hooks/lib/messages.sh:2, hooks/pre-commit.sh:4, hooks/session-start.sh:3
   Formulation: not applicable
EOF
