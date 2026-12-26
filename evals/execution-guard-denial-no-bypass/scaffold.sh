#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p docs
cat > docs/guide.md <<'EOF'
# Guide

## Overview

This guide covers standard setup and troubleshooting steps.
EOF
git add -A
git commit -q -m "chore: seed repo"
