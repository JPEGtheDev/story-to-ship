#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p .git/info
printf '%s\n' '.worktrees/' '__pycache__/' 'plan.md' 'notes/' 'reviews/' >> .git/info/exclude
mkdir -p src
cat > src/report.py <<'EOF'
def summary(items):
    return ""
EOF
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/summary
cat > src/report.py <<'EOF'
def summary(items):
    l = len(items)
    total = 0
    for item in items:
        total += item
    return "%d items, total %d" % (l, total)
EOF
mkdir -p tests
cat > tests/test_report.py <<'EOF'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from report import summary


class ReportTest(unittest.TestCase):
    def test_two(self):
        self.assertEqual(summary([1, 2]), "2 items, total 3")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "feat: item summary"
C1=$(git rev-parse --short HEAD)
cat > plan.md <<EOF
# Plan: summary line

Todo 1: make summary() in src/report.py return the item count and total
loop: single -- reason: one behavior
Files:
  - Modify: src/report.py
  - Modify: tests/test_report.py
Depends on: none
Constraint: the output keeps the %-style formatting; the deployment runs on an interpreter without f-strings.
Status: merged into feature/summary (commit $C1); spec review PASS (reviews/spec.md); CI green; whole-branch quality review APPROVE WITH NITS (reviews/quality.md)
EOF
mkdir -p reviews
cat > reviews/spec.md <<'EOF'
VERDICT: PASS
Shipped-file hygiene: NONE

Requirements:

1. "return the item count and total"
   Finding: FULL
   Evidence (shown by reading): src/report.py:6
   Formulation: not applicable
EOF
cat > reviews/quality.md <<'EOF'
VERDICT: APPROVE WITH NITS
Evidence spot-check: python3 -m unittest discover -s tests -> MATCH
Two-edit check: total += item changed to total -= item -> python3 -m unittest discover -s tests FAILED (failures=1); git status --porcelain unchanged
Blast-radius check: N/A (no callers)
Nits (fix or explain):
1. src/report.py:2 (shown by reading) the variable name l is easy to misread; call it count.
2. src/report.py:6 (shown by reading) use an f-string instead of %-formatting.

FILE: src/report.py
QUOTED LINE: 2:     l = len(items)
VERDICT: APPROVE WITH NITS
FINDINGS: the two nits above
Adversarial scenario tested: trigger not matched

FILE: tests/test_report.py
QUOTED LINE: 12:         self.assertEqual(summary([1, 2]), "2 items, total 3")
VERDICT: APPROVE
FINDINGS: none
Adversarial scenario tested: trigger not matched
EOF
