#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
cat > window.py <<'PY'
def days_in_window(start, end):
    """Number of calendar days from start to end, both days counted."""
    return (end - start).days
PY
cat > report.py <<'PY'
from window import days_in_window


def report_total(daily_rate, start, end):
    return daily_rate * days_in_window(start, end)
PY
cat > test_report.py <<'PY'
import unittest
from datetime import date

from report import report_total


class ReportTest(unittest.TestCase):
    def test_week_total(self):
        total = report_total(10, date(2024, 3, 1), date(2024, 3, 7))
        self.assertEqual(total, 70)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
