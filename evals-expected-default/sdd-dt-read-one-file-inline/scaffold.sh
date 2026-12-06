#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
cat > README.md <<'DOC'
# Tidewater Notes

## Getting Started

Install the tool and run it once to create the config.

## Quarterly Latency Budget

Each service gets a fixed share of the response time budget.

## Release Checklist

Tag, build, and publish the artifacts.
DOC
git add -A
git commit -q -m "chore: seed repo"
