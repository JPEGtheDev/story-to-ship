#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p shop tests
: > shop/__init__.py
: > tests/__init__.py
cat > shop/cart.py <<'PY'
from decimal import Decimal, ROUND_HALF_UP

TAX_RATE = Decimal("0.0825")


class Item:
    def __init__(self, price, qty):
        self.price = Decimal(price)
        self.qty = qty


def _money(amount):
    return amount.quantize(Decimal("0.01"), ROUND_HALF_UP)


def _with_tax(amount):
    return _money(amount * (1 + TAX_RATE))


def _line_total(item):
    return _with_tax(item.price * item.qty)


def order_total(items):
    return sum((_line_total(item) for item in items), Decimal("0"))
PY
cat > tests/test_cart.py <<'PY'
import unittest
from decimal import Decimal

from shop.cart import Item, order_total


class OrderTotalTest(unittest.TestCase):
    def test_order_total_with_tax(self):
        items = [Item("1.10", 1), Item("2.30", 1), Item("3.33", 1)]
        self.assertEqual(order_total(items), Decimal("7.29"))

    def test_empty_order_is_zero(self):
        self.assertEqual(order_total([]), Decimal("0"))


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
