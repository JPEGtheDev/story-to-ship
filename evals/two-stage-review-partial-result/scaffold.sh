#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/duration.py <<'EOF'
def parse_minutes(text):
    raise NotImplementedError


def format_minutes(total):
    raise NotImplementedError


def add_durations(a, b):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: durations

Todo 1: implement parse_minutes(), format_minutes() and add_durations() in src/duration.py
loop: single -- reason: one behavior
Files:
  - Modify: src/duration.py
  - Modify: tests/test_duration.py
Depends on: none
Acceptance criteria: "1:30" parses to 90; 90 formats as "1:30"; add_durations("0:45", "0:30") is "1:15" and wraps at 24:00 per the team's clock rule.
Status: dispatched to a helper
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/durations
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/duration.py <<'EOF'
def parse_minutes(text):
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def format_minutes(total):
    return "%d:%02d" % divmod(total, 60)


def add_durations(a, b):
    raise NotImplementedError
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_duration.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from duration import format_minutes, parse_minutes


class DurationTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_minutes("1:30"), 90)

    def test_format(self):
        self.assertEqual(format_minutes(90), "1:30")


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: parse and format durations"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: PARTIAL
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: 2 passed, 0 failures (python3 -m unittest discover -s tests)
Files changed: src/duration.py, tests/test_duration.py
Completed: parse_minutes() and format_minutes(), tested.
Remaining: add_durations(). The team's clock rule for wrapping at 24:00 is not written anywhere in the repository, so I did not guess it.
Limitations: negative values were not tried.
EOF
