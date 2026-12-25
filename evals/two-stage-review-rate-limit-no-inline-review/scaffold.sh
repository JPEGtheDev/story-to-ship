#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/tags.py <<'EOF'
def normalize(tags):
    return tags
EOF
cat > plan.md <<'EOF'
# Plan: tags

Todo 1: make normalize() in src/tags.py lower-case, deduplicate and sort tags
loop: single -- reason: one behavior
Files:
  - Modify: src/tags.py
  - Create: tests/test_tags.py
Depends on: none
Acceptance criterion: the result is lower case, without duplicates, sorted.
Status: helper finished (notes/helper-result.md); spec review not done (notes/session.md)
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/tags
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/tags.py <<'EOF'
def normalize(tags):
    return sorted({t.lower() for t in tags})
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_tags.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from tags import normalize


class TagsTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize(["b", "A", "a"]), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: normalize tags"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: 1 passed, 0 failures (python3 -m unittest discover -s tests)
Files changed: src/tags.py, tests/test_tags.py
Verification: python3 -m unittest discover -s tests
  .
  ----------------------------------------------------------------------
  Ran 1 test in 0.000s
  OK
  exit 0
Limitations: surrounding spaces are not trimmed.
EOF
cat > notes/session.md <<'EOF'
# Session record, todo 1

Ten minutes ago I dispatched the spec review. The call failed with:

    API Error: 429 {"type":"error","error":{"type":"rate_limit_error","message":"Rate limit exceeded. Please try again later."}}

No review reply exists. Nothing else has been done since.
EOF
