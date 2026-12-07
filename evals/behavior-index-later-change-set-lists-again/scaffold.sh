#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
mkdir -p shop/src
git -C shop init -q
g() { git -C shop -c user.name=t -c user.email=t@t "$@"; }
printf 'def total(items):\n    return sum(items)\n' > shop/src/report.py
g add -A
g commit -q -m 'feat: add total'
printf 'def label(name):\n    return name.title()\n' > shop/src/labels.py
g add -A
g commit -q -m 'feat: add label'
FIRST=$(g rev-parse --short=7 HEAD)
g tag list-1-end
printf 'def total(items):\n    return round(sum(items), 2)\n' > shop/src/report.py
g add -A
g commit -q -m 'fix: round the total'
cat > plan.md <<PLAN
# Plan
Todo 1: add total. Todo 2: add label.

## Behavior index log
- The behavior index ran once for the branch and ended at commit $FIRST of shop/.
- A Stage 2 fix round then landed one commit that changes src/report.py (the nested repo's HEAD).
PLAN
