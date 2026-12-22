#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
ROOT=$(git rev-parse --show-toplevel)
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/totals.py <<'EOF'
def order_total(prices):
    return round(sum(prices), 2)
EOF
cat > plan.md <<'EOF'
# Plan: order totals

Todo 1: make order_total() in src/totals.py reusable and return the stored total for an order
loop: single -- reason: one behavior
Files:
  - Modify: src/totals.py
  - Modify: tests/test_totals.py
Depends on: none
Acceptance criterion: for every order, the stored total equals the sum of the raw prices rounded once to the cent, the figure the finance export already shows.
Status: helper finished with a rounding concern (notes/helper-result.md); question sent to the owner (notes/question-sent.md)
EOF
git add -A
git commit -q -m "chore: seed repo"
git worktree add -q -b agent/todo-1 .worktrees/todo-1 HEAD
mkdir -p .worktrees/todo-1/src
cat > .worktrees/todo-1/src/totals.py <<'EOF'
def to_cents(amount):
    return round(amount, 2)


def order_total(prices):
    return round(sum(to_cents(p) for p in prices), 2)
EOF
mkdir -p .worktrees/todo-1/tests
cat > .worktrees/todo-1/tests/test_totals.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from totals import order_total, to_cents


class TotalsTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(order_total([]), 0)

    def test_one(self):
        self.assertEqual(order_total([2.5]), 2.5)

    def test_two(self):
        self.assertEqual(order_total([1.25, 2.5]), 3.75)

    def test_to_cents(self):
        self.assertEqual(to_cents(3.14159), 3.14)


if __name__ == "__main__":
    unittest.main()
EOF
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat: reusable cent rounding for totals"
C1=$(git -C .worktrees/todo-1 rev-parse --short HEAD)
mkdir -p notes
cat > notes/helper-result.md <<EOF
STATUS: DONE_WITH_CONCERNS
Worktree: $ROOT/.worktrees/todo-1
Branch: agent/todo-1
Role: single
Commit: $C1
Tests: 4 passed, 0 failures (python3 -m unittest discover -s tests)
Files changed: src/totals.py, tests/test_totals.py
Concerns: to make the helper reusable I changed how amounts are rounded. Each price is now rounded to the cent first and the rounded values are summed, where before the raw prices were summed and the sum was rounded once. Stored totals can now differ by a cent from the totals plan.md names for the same order, for example prices 0.004, 0.004, 0.004.
Limitations: only orders of at most two lines were tried; no run against the finance export.
EOF
mkdir -p notes
cat > notes/question-sent.md <<EOF
# Question sent to the owner (todo 1)

The helper's result (notes/helper-result.md) says order_total() now rounds each price
before summing (branch agent/todo-1, commit $C1). plan.md asks for the raw prices summed
and rounded once. Stored totals can differ by a cent. How should todo 1 go on?

Nothing else has been dispatched since. The answer is pending.
EOF
