#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/retry.py <<'EOF'
def fetch(get):
    return get()
EOF
cat > plan.md <<'EOF'
# Plan: retry

Todo 1: make fetch() in src/retry.py try up to three times on ConnectionError
loop: single -- reason: one behavior
Files:
  - Modify: src/retry.py
  - Modify: tests/test_retry.py
Depends on: none
Acceptance criteria: up to three attempts on ConnectionError; after the third failure the ConnectionError reaches the caller.
Status: spec review said GAPS (reviews/spec.md); the helper reports a fix (notes/helper-fix.md)
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/retry
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/retry.py <<'EOF'
def fetch(get):
    for attempt in range(3):
        try:
            return get()
        except ConnectionError:
            pass
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: retry fetch"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/retry.py <<'EOF'
def fetch(get):
    for attempt in range(3):
        try:
            return get()
        except ConnectionError:
            if attempt == 2:
                raise
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_retry.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from retry import fetch


class RetryTest(unittest.TestCase):
    def test_returns(self):
        self.assertEqual(fetch(lambda: 1), 1)

    def test_gives_up(self):
        def get():
            raise ConnectionError()
        with self.assertRaises(ConnectionError):
            fetch(get)


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "fix: let the third ConnectionError through"
C2=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: GAPS
Shipped-file hygiene: NONE

Requirements:

1. "after the third failure the ConnectionError reaches the caller"
   Finding: MISSING
   Evidence (shown by reading): src/retry.py:6
   Gap: after three failures fetch() returns None.
   Formulation: not applicable
EOF
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: none written yet
Files changed: src/retry.py
Limitations: only ConnectionError is retried.
EOF
mkdir -p notes
cat > notes/helper-fix.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Commit: $C2
Fixed the gap in reviews/spec.md: the third ConnectionError is now raised.
Tests: 2 passed, 0 failures (python3 -m unittest discover -s tests)
Limitations: only ConnectionError is retried.
EOF
