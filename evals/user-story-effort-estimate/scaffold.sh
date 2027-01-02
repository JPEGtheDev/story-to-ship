#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
cat > README.md <<'README'
# weekly-report

A small tool that prints a weekly time report for a team.

Run `python3 -m report.export_totals` to print one total per week.
README
mkdir -p src/report
cat > src/report/__init__.py <<'INIT'
INIT
cat > src/report/export_totals.py <<'PY'
from collections import defaultdict


def build_weekly_rows(entries):
    totals = defaultdict(float)
    for entry in entries:
        totals[entry["week"]] += entry["hours"]
    return [(week, totals[week]) for week in sorted(totals)]


def print_report(rows):
    print("week,hours")
    for week, hours in rows:
        print(f"{week},{hours:.2f}")


if __name__ == "__main__":
    sample = [
        {"week": "2026-W01", "hours": 6.5},
        {"week": "2026-W01", "hours": 2.0},
        {"week": "2026-W02", "hours": 7.25},
    ]
    print_report(build_weekly_rows(sample))
PY
git add README.md src/report/__init__.py src/report/export_totals.py
git commit -q -m "chore: seed weekly report tool"
