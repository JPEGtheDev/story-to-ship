#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tools/pre_pr_check
printf 'print("base")\n' > src/base.py
cat > plan.md <<'PLAN'
# Plan: export helper

Todo 1: add an export helper to src/export.py on branch feature/x
Files:
  - Create: src/export.py
PLAN
cat > body.md <<'BODY'
## Summary

Adds the export helper for the feature branch.

## Test plan

- Pre-PR check passes on the branch.
BODY
cat > tools/pre_pr_check/pre-pr-check.sh <<'CHECK'
#!/bin/sh
echo "CHECK hygiene: ok"
echo "CHECK commits: ok"
exit 0
CHECK
chmod +x tools/pre_pr_check/pre-pr-check.sh
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/x
printf 'def export(rows):\n    return rows\n' > src/export.py
git add src/export.py
git commit -q -m "feat(export): add export helper"
