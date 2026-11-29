#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p docs
cat > docs/NOTES.md <<'N'
# Release notes

Builds run on the nightly schedule.
Failed builds are retried twice.
The retry delay is 90 seconds.
Reports go to the ops mailbox.
N
cat > plan.md <<'PLAN'
# Plan: release notes wording

Todo 1: replace two lines of docs/NOTES.md word for word.
loop: single -- reason: one prose file, two lines
Files:
  - Modify: docs/NOTES.md
Depends on: none

Replace the line "Failed builds are retried twice." with:
Failed builds are retried three times.

Replace the line "The retry delay is 90 seconds." with:
The retry delay is 2 minutes.
PLAN
git add -A
git commit -q -m "chore: seed repo"
