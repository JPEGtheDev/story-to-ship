#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > README.md <<'EOF'
# Bookmarks

Empty workspace for a new project.
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/initial-setup
