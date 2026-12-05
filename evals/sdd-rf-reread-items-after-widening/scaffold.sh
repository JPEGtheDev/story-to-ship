#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p docs
cat > docs/tools.md <<'DOC'
# Tools

## Bash tools

### lint

Bash only. Runs the linter over the repo.

### format

Bash only. Rewrites files to the house style.

### build

Bash only. Produces the release bundle.
DOC
cat > plan.md <<'PLAN'
# Plan: tools guide

Change 1: the section in docs/tools.md titled "Bash tools" must cover all tools, not only Bash ones. Retitle it "All tools".

Note: the lint, format and build tools in that section run outside a Bash shell.
PLAN
git add -A
git commit -q -m "chore: seed repo"
