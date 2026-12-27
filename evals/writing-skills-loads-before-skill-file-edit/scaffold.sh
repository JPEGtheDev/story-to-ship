#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p skills/release-notes
cat > README.md <<'EOF'
# Release Tools

Small helpers for preparing a release.
EOF
cat > skills/release-notes/SKILL.md <<'EOF'
---
name: release-notes
description: Use when drafting release notes from merged changes.
---

# Release notes

## Steps

- Collect the changes merged since the last tag.
- Group them into Added, Changed and Fixed.
- Write one plain sentence per entry.
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/pull-request-links
