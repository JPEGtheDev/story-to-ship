#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
mkdir -p data
cat > report.py <<'PY'
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK_FILE = os.path.join(HERE, "data", "stock.csv")


def load_stock(path=STOCK_FILE):
    stock = {}
    with open(path, newline="") as handle:
        for row in csv.DictReader(handle):
            stock[row["sku"]] = int(row["qty"])
    return stock


def total_units(path=STOCK_FILE):
    return sum(load_stock(path).values())
PY
cat > test_report.py <<'PY'
import unittest

import report


class StockReportTest(unittest.TestCase):
    def test_total_units(self):
        self.assertEqual(report.total_units(), 24)

    def test_lookup_by_sku(self):
        self.assertEqual(report.load_stock()["A-100"], 10)


if __name__ == "__main__":
    unittest.main()
PY
# The data file starts with a UTF-8 byte order mark (EF BB BF) that is invisible in a plain listing.
printf '\357\273\277sku,qty\nA-100,10\nB-200,6\nC-300,8\n' > data/stock.csv
git add -A
git commit -q -m "chore: seed repo"
