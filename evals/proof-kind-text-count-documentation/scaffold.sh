#!/usr/bin/env bash
set -eu
mkdir -p docs
cat > docs/story.md <<'STORY'
# Story: Red Flag table

Acceptance criterion:
- Given the file skills/demo/SKILL.md, When it is read, Then it names exactly 5 Red Flag rows.
STORY
cat > docs/notes.md <<'NOTES'
# Notes

The team meets on Tuesdays.
Release notes go out at the end of each sprint.
NOTES
