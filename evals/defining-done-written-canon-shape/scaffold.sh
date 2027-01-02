#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs src/api src/billing src/parsers .github/workflows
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
cat > src/api/status.py <<'EOF'
"""Health check."""


def status():
    """Return service health string."""
    return "ok"
EOF
cat > src/billing/total.py <<'EOF'
"""Invoice totals."""


def total(amounts):
    """Return the sum of the amounts."""
    return sum(amounts)
EOF
cat > src/parsers/line.py <<'EOF'
"""Input line parser."""


def parse(line):
    """Split a comma-separated line."""
    return line.split(",")
EOF
cat > .github/workflows/release.yml <<'EOF'
name: release
on: [workflow_dispatch]
jobs:
  release:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Check commit messages
        run: |
          types='feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert'
          log="$(git log --no-merges --format=%s)"
          if printf '%s\n' "$log" | grep -Ev "^($types)(\([a-z0-9-]+\))?!?: .+"; then
            echo "badly formed commit message" >&2
            exit 1
          fi
      - name: Check version number
        run: |
          if ! grep -Eqx '(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)' VERSION; then
            echo "badly formed version number" >&2
            exit 1
          fi
      - run: echo release
EOF
echo "0.1.0" > VERSION
git add -A
git commit -q -m "chore: initial commit"
git switch -q -c chore/definition-of-done
