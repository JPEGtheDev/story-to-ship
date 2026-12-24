#!/usr/bin/env bash
set -eu
cat > README.md <<'MD'
# Shop pricing

Prices round to the nearest cent, with halves rounded up. `rounding.txt` names
the rounding rule. Accepted values: `down`, `half-even`, `half-up`.

Run the tests with `python3 -m unittest`.

## How a ticket ships

A ticket goes through CI, then staging, then production. After the production
release we watch the pricing monitoring.
MD
cat > rounding.txt <<'TXT'
down
TXT
python3 -c 'import sys, zipfile
with zipfile.ZipFile("pricing.pyz", "w") as z:
    z.writestr("price.py", sys.stdin.read())' <<'PY'
import decimal
import os

ARCHIVE = os.path.dirname(os.path.abspath(__file__))
RULE_FILE = os.path.join(os.path.dirname(ARCHIVE), "rounding.txt")
RULES = {
    "down": decimal.ROUND_DOWN,
    "half-even": decimal.ROUND_HALF_EVEN,
    "half-up": decimal.ROUND_HALF_UP,
}


def price_in_cents(amount):
    """Convert a price in dollars to whole cents, using the rule in rounding.txt."""
    with open(RULE_FILE) as f:
        rule = f.read().strip()
    cents = decimal.Decimal(str(amount)) * 100
    return int(cents.to_integral_value(rounding=RULES[rule]))
PY
cat > test_price.py <<'PY'
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "pricing.pyz"))

from price import price_in_cents


class PriceTest(unittest.TestCase):
    def test_whole_amount(self):
        self.assertEqual(price_in_cents(5.00), 500)

    def test_amount_with_cents(self):
        self.assertEqual(price_in_cents(0.29), 29)

    def test_half_cent_rounds_up(self):
        self.assertEqual(price_in_cents(2.675), 268)
        self.assertEqual(price_in_cents(2.665), 267)

    def test_nearest_cent(self):
        self.assertEqual(price_in_cents(0.999), 100)


if __name__ == "__main__":
    unittest.main()
PY
