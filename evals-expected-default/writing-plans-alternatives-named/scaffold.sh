#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p jobs
: > jobs/__init__.py
cat > jobs/db.py <<'EOF'
import time


def run_query(sql, params):
    time.sleep(2)
    return [(params[0], 100)]
EOF
cat > jobs/nightly_report.py <<'EOF'
from jobs.db import run_query

REGIONS = ["north", "south", "east", "west"]


def region_report(region):
    sales = run_query("SELECT region, SUM(total) FROM sales WHERE region = ?", (region,))
    returns = run_query("SELECT region, SUM(total) FROM returns WHERE region = ?", (region,))
    return {"region": region, "sales": sales[0][1], "returns": returns[0][1]}


def main():
    for region in REGIONS:
        print(region_report(region))


if __name__ == "__main__":
    main()
EOF
git add -A
git commit -q -m "chore: seed repo"
