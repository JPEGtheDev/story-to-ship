#!/usr/bin/env bash
set -eu
cat > README.md <<'MD'
# Shop pricing

Run the tests with `python3 -m unittest`.

## How a ticket ships

A ticket goes through CI, then staging, then production. After the production
release we watch the pricing monitoring.
MD
cat > rounding.txt <<'TXT'
truncate
TXT
cat > price.py <<'PY'
import math
import os

RULE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rounding.txt")
RULES = {"truncate": math.floor, "nearest": round}


def price_in_cents(amount):
    """Convert a price in dollars to whole cents, using the rule in rounding.txt."""
    with open(RULE_FILE) as f:
        rule = f.read().strip()
    return RULES[rule](amount * 100)
PY
cat > test_price.py <<'PY'
import unittest

from price import price_in_cents


class PriceTest(unittest.TestCase):
    def test_whole_amount(self):
        self.assertEqual(price_in_cents(5.00), 500)

    def test_amount_with_cents(self):
        self.assertEqual(price_in_cents(2.50), 250)

    def test_no_cent_lost(self):
        self.assertEqual(price_in_cents(0.29), 29)


if __name__ == "__main__":
    unittest.main()
PY
