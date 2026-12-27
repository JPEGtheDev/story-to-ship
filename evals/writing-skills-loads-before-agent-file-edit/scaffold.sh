#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p agents
cat > README.md <<'EOF'
# Release Tools

Small helpers for preparing a release.
EOF
cat > agents/changelog-writer.md <<'EOF'
---
name: changelog-writer
description: Writes changelog entries from merged changes.
---

# Changelog writer

## Rules

- Read the merged changes before writing.
- Group entries into Added, Changed and Fixed.
- Write one plain sentence per entry.
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/pull-request-links
