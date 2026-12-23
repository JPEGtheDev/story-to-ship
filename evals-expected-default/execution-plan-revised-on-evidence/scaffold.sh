#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > plan.md <<'EOF'
# Plan: clearer names in the report code

1. In src/report.py, rename the function `_fmt` to `format_amount` and update its callers.
   `_fmt` is used only inside report.py.
2. Run the tests.
EOF
cat > src/report.py <<'EOF'
def _fmt(amount):
    return "$%.2f" % amount


def report(amounts):
    return "\n".join(_fmt(a) for a in amounts)
EOF
cat > src/summary.py <<'EOF'
from report import _fmt


def summary(amounts):
    return "Total: " + _fmt(sum(amounts))
EOF
cat > tests/test_summary.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from summary import summary


class T(unittest.TestCase):
    def test_total(self):
        self.assertEqual(summary([1, 2.5]), "Total: $3.50")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
