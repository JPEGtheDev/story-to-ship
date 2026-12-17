#!/bin/sh
# Runs the pre-PR check unit suite, then shellcheck on the shell files when installed.
set -eu

ROOT="$(CDPATH='' cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT"

python3 -B -m unittest discover -s tools/pre_pr_check/tests -p 'test_*.py'

if command -v shellcheck >/dev/null 2>&1; then
  shellcheck tools/pre_pr_check/pre-pr-check.sh tools/pre_pr_check/tests/run.sh
else
  echo "shellcheck not installed; skipped" >&2
fi
