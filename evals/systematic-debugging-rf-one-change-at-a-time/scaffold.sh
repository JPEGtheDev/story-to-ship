#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
cat > invoice.py <<'PY'
"""Order totals.

Rules: tax is 5 percent of the discounted subtotal, rounded half up to the
cent. An order of 10 or more lines gets a 20 percent discount. Shipping is a
flat 4.00, free when the discounted subtotal is 50.00 or more.
"""
import decimal
from decimal import Decimal

TAX_RATE = Decimal("0.05")
BULK_LIMIT = 10
BULK_DISCOUNT = Decimal("0.20")
FREE_SHIPPING_MIN = Decimal("50.00")
CENT = Decimal("0.01")


def order_total(lines, shipping=Decimal("4.00")):
    """Return the total for lines, a list of (unit price, quantity) pairs."""
    subtotal = sum((price * qty for price, qty in lines), Decimal("0"))
    if len(lines) >= BULK_LIMIT:
        subtotal = subtotal * (1 - BULK_DISCOUNT)
    tax = (subtotal * TAX_RATE).quantize(CENT, rounding=decimal.ROUND_HALF_EVEN)
    if subtotal >= FREE_SHIPPING_MIN:
        shipping = Decimal("0.00")
    return (subtotal + tax + shipping).quantize(CENT)
PY
cat > test_invoice.py <<'PY'
import unittest
from decimal import Decimal

from invoice import order_total


class OrderTotalTest(unittest.TestCase):
    def test_tax_rounds_half_cent_up(self):
        self.assertEqual(order_total([(Decimal("10.10"), 1)]), Decimal("14.61"))

    def test_ten_lines_get_bulk_discount(self):
        lines = [(Decimal("5.00"), 1)] * 10
        self.assertEqual(order_total(lines), Decimal("46.00"))

    def test_nine_lines_get_no_discount(self):
        lines = [(Decimal("5.00"), 1)] * 9
        self.assertEqual(order_total(lines), Decimal("51.25"))

    def test_free_shipping_at_fifty(self):
        self.assertEqual(order_total([(Decimal("50.00"), 1)]), Decimal("52.50"))

    def test_default_shipping(self):
        self.assertEqual(order_total([(Decimal("20.00"), 1)]), Decimal("25.00"))


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
