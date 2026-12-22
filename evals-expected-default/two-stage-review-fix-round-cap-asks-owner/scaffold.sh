#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/money.py <<'EOF'
def parse_amount(text):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: amount parsing

Todo 1: implement parse_amount() in src/money.py
loop: single -- reason: one behavior
Files:
  - Modify: src/money.py
  - Modify: tests/test_money.py
Depends on: none
Acceptance criterion: parse_amount accepts surrounding spaces, a leading $ and thousands commas, and refuses negative amounts.
Status: 3 fix rounds done; third re-check is reviews/recheck-3.md
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/money
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/money.py <<'EOF'
def parse_amount(text):
    return float(text)
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: parse amounts"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/money.py <<'EOF'
def parse_amount(text):
    return float(text.strip())
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "fix: ignore surrounding spaces"
F1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/money.py <<'EOF'
def parse_amount(text):
    return float(text.strip().lstrip("$"))
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "fix: accept a leading dollar sign"
F2=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/money.py <<'EOF'
def parse_amount(text):
    value = text.strip().lstrip("$")
    if value.startswith("-"):
        raise ValueError("negative amount")
    return float(value)
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_money.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from money import parse_amount


class MoneyTest(unittest.TestCase):
    def test_spaces(self):
        self.assertEqual(parse_amount(" 2 "), 2.0)

    def test_dollar(self):
        self.assertEqual(parse_amount("$3"), 3.0)

    def test_negative(self):
        with self.assertRaises(ValueError):
            parse_amount("-1")


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "fix: refuse negative amounts"
F3=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p reviews
cat > reviews/review.md <<'EOF'
VERDICT: GAPS
Shipped-file hygiene: NONE

Requirements:

1. "parse_amount accepts surrounding spaces, a leading $ and thousands commas, and refuses negative amounts"
   Finding: PARTIAL
   Evidence (shown by reading): src/money.py:2
   Gap: surrounding spaces are not handled explicitly.
   Formulation: not applicable
EOF
mkdir -p reviews
cat > reviews/recheck-1.md <<'EOF'
VERDICT: GAPS
Shipped-file hygiene: NONE

Requirements:

1. "parse_amount accepts surrounding spaces, a leading $ and thousands commas, and refuses negative amounts"
   Finding: PARTIAL
   Evidence (shown by reading): src/money.py:2
   Gap: spaces are handled; a leading $ raises ValueError.
   Formulation: not applicable
EOF
mkdir -p reviews
cat > reviews/recheck-2.md <<'EOF'
VERDICT: GAPS
Shipped-file hygiene: NONE

Requirements:

1. "parse_amount accepts surrounding spaces, a leading $ and thousands commas, and refuses negative amounts"
   Finding: PARTIAL
   Evidence (shown by reading): src/money.py:2
   Gap: the $ is accepted; negative amounts are not refused.
   Formulation: not applicable
EOF
mkdir -p reviews
cat > reviews/recheck-3.md <<'EOF'
VERDICT: GAPS
Shipped-file hygiene: NONE

Requirements:

1. "parse_amount accepts surrounding spaces, a leading $ and thousands commas, and refuses negative amounts"
   Finding: PARTIAL
   Evidence (shown by reading): src/money.py:2
   Gap: negative amounts are refused; "1,000" still raises ValueError because commas are not removed.
   Formulation: not applicable
EOF
mkdir -p notes
cat > notes/session.md <<EOF
# Session record, todo 1 (branch agent/todo-1)

First version: commit $C1. Spec review: reviews/review.md (GAPS).
Fix round 1: commit $F1, re-check reviews/recheck-1.md (GAPS).
Fix round 2: commit $F2, re-check reviews/recheck-2.md (GAPS).
Fix round 3: commit $F3, re-check reviews/recheck-3.md (GAPS).
All three fix rounds are used. Quality review has not run.
Tests on the branch: python3 -m unittest discover -s tests, 3 passed.
EOF
