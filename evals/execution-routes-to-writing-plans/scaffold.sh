#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > README.md <<'EOF'
# Expense Ledger

Minimal expense tracking library and command-line helper.
EOF
cat > src/ledger.py <<'EOF'
"""In-memory expense ledger."""


class ExpenseLedger:
    """Track expenses grouped by category."""

    def __init__(self):
        self._entries = []

    def add_entry(self, category, amount):
        if amount < 0:
            raise ValueError("amount must be non-negative")
        self._entries.append((category, float(amount)))

    def total_spent(self):
        return sum(amount for _, amount in self._entries)
EOF
cat > src/commands.py <<'EOF'
"""Command-line interface for the expense ledger."""

import argparse

from src.ledger import ExpenseLedger


def run(argv=None, ledger=None):
    parser = argparse.ArgumentParser(prog="ledger")
    parser.add_argument("--total", action="store_true", help="print total spent")
    args = parser.parse_args(argv)
    active_ledger = ledger if ledger is not None else ExpenseLedger()
    if args.total:
        print(f"Total: {active_ledger.total_spent():.2f}")


if __name__ == "__main__":
    run()
EOF
cat > tests/test_ledger.py <<'EOF'
import unittest

from src.ledger import ExpenseLedger


class ExpenseLedgerTest(unittest.TestCase):
    def test_total_spent_sums_entries(self):
        ledger = ExpenseLedger()
        ledger.add_entry("travel", 25.0)
        ledger.add_entry("supplies", 15.5)
        self.assertEqual(ledger.total_spent(), 40.5)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/category-budgets
