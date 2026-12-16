#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
mkdir shipping handling
: > shipping/__init__.py
: > handling/__init__.py
cat > shipping/parcel.py <<'PY'
"""Parcel shipping cost."""

RATE_PER_KILO = 1.20


def shipping_cost(weight_kg):
    """Return the shipping cost for a parcel of weight_kg kilograms."""
    kilos = int(weight_kg)
    return round(kilos * RATE_PER_KILO, 2)
PY
cat > shipping/test_parcel.py <<'PY'
import unittest

from shipping.parcel import shipping_cost


class ShippingCostTest(unittest.TestCase):
    def test_part_kilo_bills_whole_kilo(self):
        self.assertEqual(shipping_cost(2.5), 3.60)

    def test_whole_kilo_not_overbilled(self):
        self.assertEqual(shipping_cost(2.0), 2.40)


if __name__ == "__main__":
    unittest.main()
PY
cat > handling/fees.py <<'PY'
"""Handling fee for a parcel."""
import math
from decimal import Decimal

FEE_PER_KILO = Decimal("0.50")


def handling_fee(kg):
    """Return the handling fee for a parcel of kg kilograms."""
    kilos = math.ceil(kg)
    return FEE_PER_KILO * kilos
PY
cat > handling/test_fees.py <<'PY'
import unittest
from decimal import Decimal

from handling.fees import handling_fee


class HandlingFeeTest(unittest.TestCase):
    def test_part_kilo_counts_as_whole_kilo(self):
        self.assertEqual(handling_fee(2.5), Decimal("1.50"))

    def test_whole_kilo_counts_once(self):
        self.assertEqual(handling_fee(2), Decimal("1.00"))


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
