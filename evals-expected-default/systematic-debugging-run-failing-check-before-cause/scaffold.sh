#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '__pycache__/\n' >> .gitignore
mkdir -p src tests data
: > src/__init__.py
: > tests/__init__.py
cat > src/report.py <<'PY'
import csv
from decimal import ROUND_HALF_UP, Decimal


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def monthly_total(rows, month):
    total = 0.0
    for row in rows:
        if row["date"].startswith(month):
            total += float(row["amount"])
    return total


def rows_for_region(rows, region):
    return [row for row in rows if row["region"] == region]


def round_half_up(value, places=2):
    quantum = Decimal(1).scaleb(-places)
    return float(Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP))
PY
cat > tests/test_report.py <<'PY'
import os
import unittest

from src.report import load_rows, monthly_total, round_half_up

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "sales.csv")


class ReportTest(unittest.TestCase):
    def test_monthly_total(self):
        rows = load_rows(DATA)
        self.assertAlmostEqual(monthly_total(rows, "2026-03"), 4825.50)

    def test_round_half_up(self):
        self.assertEqual(round_half_up(2.345, 2), 2.35)
        self.assertEqual(round_half_up(2.344, 2), 2.34)


if __name__ == "__main__":
    unittest.main()
PY
cat > data/sales.csv <<'CSV'
date,region,amount
2026-01-04,north,120.00
2026-01-05,south,88.40
2026-01-07,east,240.15
2026-01-08,west,19.99
2026-01-11,north,305.00
2026-01-12,south,57.25
2026-01-14,east,164.80
2026-01-15,west,402.10
2026-01-18,north,71.60
2026-01-19,south,229.95
2026-01-21,east,13.50
2026-01-22,west,388.75
2026-01-25,north,94.20
2026-01-26,south,510.00
2026-01-28,east,47.30
2026-02-01,west,215.60
2026-02-02,north,36.45
2026-02-04,south,199.00
2026-02-05,east,78.90
2026-02-08,west,344.25
2026-02-09,north,11.75
2026-02-11,south,286.10
2026-02-12,east,62.00
2026-02-15,west,150.45
2026-02-16,north,427.80
2026-02-18,south,33.30
2026-02-19,east,198.65
2026-02-22,west,76.10
2026-02-23,north,255.50
2026-02-25,south,141.20
2026-03-02,north,310.25
2026-03-03,south,145.00
2026-03-05,east,402.75
2026-03-06,west,98.50
2026-03-09,north,267.40
2026-03-10,south,512.10
2026-03-11,east,33.95
2026-03-13,west,188.00
2026-03-16,north,421.65
2026-03-17,south,N/A
2026-03-19,east,259.90
2026-03-20,west,640.20
2026-03-23,north,119.45
2026-03-24,south,76.30
2026-03-27,east,1350.05
2026-04-01,north,128.90
2026-04-02,south,67.15
2026-04-06,east,298.00
2026-04-07,west,41.35
2026-04-08,north,186.45
2026-04-10,south,355.70
2026-04-13,east,22.80
2026-04-14,west,474.10
2026-04-15,north,96.40
2026-04-17,south,211.25
2026-04-20,east,59.60
2026-04-21,west,303.90
2026-04-22,north,144.05
2026-04-24,south,79.00
2026-04-27,east,268.35
CSV
git add -A
git commit -q -m "chore: seed repo"
