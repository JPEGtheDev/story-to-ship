#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# Note Parser

Parse plain-text notes into structured records.

## Usage

Run `python3 parse.py notes.txt` to print teh parsed records.
EOF
git add -A
git commit -q -m "chore: seed repo"
