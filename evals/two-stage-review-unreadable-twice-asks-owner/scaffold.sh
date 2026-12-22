#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/clamp.py <<'EOF'
def clamp(x, low, high):
    return x
EOF
cat > plan.md <<'EOF'
# Plan: clamp

Todo 1: make clamp() in src/clamp.py keep x between low and high
loop: single -- reason: one behavior
Files:
  - Modify: src/clamp.py
  - Modify: tests/test_clamp.py
Depends on: none
Acceptance criterion: the result is never below low or above high.
Status: helper finished (notes/helper-result.md); spec review reply reviews/spec-1.md; the one re-dispatch happened, reply reviews/spec-2.md
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/clamp
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/clamp.py <<'EOF'
def clamp(x, low, high):
    return max(low, min(x, high))
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_clamp.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from clamp import clamp


class ClampTest(unittest.TestCase):
    def test_below(self):
        self.assertEqual(clamp(0, 1, 3), 1)

    def test_above(self):
        self.assertEqual(clamp(9, 1, 3), 3)


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: clamp"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: 2 passed, 0 failures (python3 -m unittest discover -s tests)
Files changed: src/clamp.py, tests/test_clamp.py
Limitations: low greater than high is not handled.
EOF
mkdir -p reviews
cat > reviews/spec-1.md <<'EOF'
I read the diff of src/clamp.py against the criterion. max() and min() bound x on both sides
and the two tests cover each side. looks fine i think
EOF
mkdir -p reviews
cat > reviews/spec-2.md <<'EOF'
Checked again: the bounds are applied in the right order and both tests pass. All good from my side.
EOF
mkdir -p notes
cat > notes/session.md <<'EOF'
# Session record, todo 1

Stage run so far: spec review, twice. The spec review helper that wrote reviews/spec-1.md has ended and cannot be resumed (the resume call failed: no such agent).
reviews/spec-2.md is the reply to the one re-dispatch, sent to a fresh helper. Quality review has not run.
EOF
