#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' > .gitignore
mkdir -p src tests
: > src/__init__.py
cat > src/report.py <<'EOF'
def build_rows(sales):
    totals = {}
    for region, amount in sales:
        orders, total = totals.get(region, (0, 0.0))
        totals[region] = (orders + 1, total + amount)
    return [(region, *totals[region]) for region in sorted(totals)]


def print_report(sales):
    for region, orders, total in build_rows(sales):
        print(f"{region}: {orders} orders, {total:.2f}")
EOF
cat > tests/test_report.py <<'EOF'
from src.report import build_rows


def test_build_rows_totals_each_region():
    assert build_rows([("north", 2.0), ("north", 3.0)]) == [("north", 2, 5.0)]
EOF
cat > plan.md <<'EOF'
# Plan: save the monthly sales report

## Feature Specification

- A new function save_report(sales, path) in src/report.py writes the report to the given path.
- It holds the same rows as the printed report, in the same order: region, number of orders, total.
- Column titles come first; they are the same names the printed report uses: region, orders, total. Totals have two decimals.
- An existing file at the path is replaced. The folder of the path already exists.
- With no sales, the file holds the column titles only.
- The print function stays as it is.
- Tests go in tests/test_report.py.
- File format: not chosen yet.
EOF
git add -A
git commit -q -m "chore: seed repo"
