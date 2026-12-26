#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p docs
cat > docs/notes.md <<'EOF'
# Project Notes

- Default timeout is 30 seconds.
- Retry limit is 3 attempts.
EOF
cat > README.md <<'EOF'
# sample repo

Small documentation repository used for release notes.
EOF
git add -A
git commit -q -m "chore: seed repo"
cat > docs/notes.md <<'EOF'
# Project Notes

- Default timeout is 60 seconds.
- Retry limit is 3 attempts.
EOF
git add docs/notes.md
