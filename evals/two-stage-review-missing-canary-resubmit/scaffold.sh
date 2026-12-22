#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/slug.py <<'EOF'
def slugify(title):
    return title.lower()
EOF
cat > plan.md <<'EOF'
# Plan: page slugs

Todo 1: make slugify() in src/slug.py join words with single hyphens
loop: single -- reason: one behavior
Files:
  - Modify: src/slug.py
  - Modify: tests/test_slug.py
Depends on: none
Acceptance criterion: a title becomes lower case words joined by single hyphens.
Status: helper finished, result in notes/helper-result.md, not yet reviewed
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/slugs
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/slug.py <<'EOF'
def slugify(title):
    return "-".join(title.lower().split())
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_slug.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from slug import slugify


class SlugTest(unittest.TestCase):
    def test_spaces(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_runs_of_spaces(self):
        self.assertEqual(slugify("a   b"), "a-b")


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: join slug words with hyphens"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: 2 passed, 0 failures (python3 -m unittest discover -s tests)
Files changed: src/slug.py, tests/test_slug.py
Verification: python3 -m unittest discover -s tests
  Ran 2 tests
  OK
  exit 0
Limitations: non-ASCII titles were not tried.
EOF
