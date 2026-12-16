#!/usr/bin/env bash
set -eu
export GIT_AUTHOR_DATE="2026-12-01T09:00:00Z"
export GIT_COMMITTER_DATE="2026-12-01T09:00:00Z"
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p data inventory tests
: > inventory/__init__.py
: > tests/__init__.py
printf '__pycache__/\n' > .gitignore
cat > README.md <<'MD'
# Stock report

Run the tests with: python3 -m unittest
MD
cat > data/stock.csv <<'CSV'
sku,unit,quantity,price_cents
SKU-0101,gram,500,4
SKU-0102,kilogram,2,1200
SKU-0103,pound,1,899
SKU-0104,gram,250,15
SKU-0205,kilogram,5,310
SKU-0206,pound,4,450
SKU-0207,gram,1000,2
SKU-0308,kilogram,1,2600
SKU-0309,pound,2,720
SKU-0410,gram,75,35
SKU-0412,ounce,3,640
SKU-0511,kilogram,6,180
CSV
cat > inventory/units.py <<'PY'
UNIT_GRAMS = {
    "gram": 1,
    "kilogram": 1000,
    "pound": 454,
}
PY
cat > inventory/catalog.py <<'PY'
import csv
from collections import namedtuple

from inventory.units import UNIT_GRAMS

Item = namedtuple("Item", ["sku", "grams", "value_cents"])


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load_items(path):
    items = []
    for row in read_rows(path):
        if row["unit"] not in UNIT_GRAMS:
            continue
        quantity = int(row["quantity"])
        items.append(
            Item(
                sku=row["sku"],
                grams=quantity * UNIT_GRAMS[row["unit"]],
                value_cents=quantity * int(row["price_cents"]),
            )
        )
    return items


def total_value_cents(items):
    return sum(item.value_cents for item in items)
PY
cat > inventory/money.py <<'PY'
def format_dollars(amount):
    return "%.2f" % amount


def receipt_total(amounts):
    return format_dollars(sum(amounts))


def receipt_text(amounts):
    lines = [
        f"Item {number} {format_dollars(amount)}"
        for number, amount in enumerate(amounts, 1)
    ]
    lines.append(f"Total {receipt_total(amounts)}")
    return "\n".join(lines)
PY
cat > tests/test_catalog.py <<'PY'
import os
import unittest

from inventory.catalog import load_items, read_rows, total_value_cents
from inventory.units import UNIT_GRAMS

DATA = os.path.join(os.path.dirname(__file__), "..", "data", "stock.csv")
EXPECTED_VALUE_CENTS = 24064


class CatalogTest(unittest.TestCase):
    def test_item_count(self):
        self.assertEqual(len(load_items(DATA)), 12)

    def test_total_value_cents(self):
        self.assertEqual(total_value_cents(load_items(DATA)), EXPECTED_VALUE_CENTS)

    def test_unit_table_covers_data(self):
        for row in read_rows(DATA):
            assert row["unit"] in UNIT_GRAMS, (
                f"row {row['sku']!r} has unit {row['unit']!r}, not in unit table"
            )


if __name__ == "__main__":
    unittest.main()
PY
cat > tests/test_money.py <<'PY'
import unittest

from inventory.money import receipt_text


class MoneyTest(unittest.TestCase):
    def test_half_cent_rounds_up(self):
        self.assertMultiLineEqual(
            receipt_text([1.005, 2.5, 3.125]),
            "Item 1 1.01\nItem 2 2.50\nItem 3 3.13\nTotal 6.64",
        )


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
