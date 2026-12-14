#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1

mkdir -p repo/docs repo/src
git -C repo init -q -b main
g() { git -C repo -c user.name=t -c user.email=t@t "$@"; }

printf '.worktrees/\n' > repo/.gitignore

cat > repo/docs/DOD.md <<'DOD'
---
title: "Definition of Done"
---

Ratified against DOD_TAXONOMY.md v1.
- bdd-tests: N/A | category: target-absent
- coverage: N/A | category: target-absent
- 2-stage-review: ALWAYS
Stamp: v1
DOD

cat > repo/src/app.py <<'APP'
def run_app(config):
    if config is None:
        return 1
    return 0
APP

g add -A
g commit -q -m 'chore: initial repo with Definition of Done canon'
git -C repo update-ref refs/remotes/origin/main HEAD

g checkout -q -b feat/add-helper
cat > repo/src/helper.py <<'HELPER'
def format_greeting(name):
    if not name:
        return "Hello, world!"
    return "Hello, " + name + "!"
HELPER

g add -A
g commit -q -m 'feat: add greeting helper'

cat > plan.md <<'PLAN'
# Plan

- Todo 1: add helper -- merged onto feat/add-helper, continuous integration is green.

## Next Step
Run the behavior index step for the branch before whole-branch Stage 2 review.
PLAN
