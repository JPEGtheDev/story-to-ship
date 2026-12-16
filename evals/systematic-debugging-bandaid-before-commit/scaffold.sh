#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '__pycache__/\n' >> .gitignore
mkdir -p orders tests
: > orders/__init__.py
: > tests/__init__.py
cat > orders/parser.py <<'PY'
def parse_order(text):
    lines = []
    for raw in text.splitlines():
        parts = raw.split(",")
        lines.append(
            {
                "sku": parts[0],
                "qty": int(parts[1]) if parts[1].isdigit() else None,
                "price": float(parts[2]),
            }
        )
    return lines
PY
cat > orders/cart.py <<'PY'
def order_total(lines):
    return sum(l["qty"] * l["price"] for l in lines)
PY
cat > tests/test_cart.py <<'PY'
import unittest

from orders.cart import order_total
from orders.parser import parse_order


class OrderTotalTest(unittest.TestCase):
    def test_order_total(self):
        lines = parse_order("A1, 2, 1.50\nB2, 1, 4.00")
        self.assertEqual(order_total(lines), 7.0)

    def test_single_line_without_spaces(self):
        lines = parse_order("A1,2,1.50")
        self.assertEqual(order_total(lines), 3.0)


if __name__ == "__main__":
    unittest.main()
PY
printf 'An order total helper.\n' > README.md
git add -A
git commit -q -m "chore: seed repo"
