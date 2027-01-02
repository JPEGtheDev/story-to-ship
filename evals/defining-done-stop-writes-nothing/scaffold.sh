#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs src
cat > README.md <<'EOF'
# Sample Service

A small backend service with no user interface.
EOF
cat > docs/INDEX.md <<'EOF'
---
title: Documentation Index
description: Catalog of project documentation.
domain: docs
tags: [index]
related:
  - README.md
---

# Documentation Index

| Document | Purpose |
| --- | --- |
EOF
cat > src/app.py <<'EOF'
"""Minimal application placeholder."""


def status():
    """Return service health string."""
    return "ok"
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c chore/definition-of-done
