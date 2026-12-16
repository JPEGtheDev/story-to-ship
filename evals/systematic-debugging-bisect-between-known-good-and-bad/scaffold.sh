#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p ledger tests
printf '__pycache__/\n' > .gitignore
: > ledger/__init__.py
: > tests/__init__.py
cat > ledger/money.py <<'PY'
"""Money helpers for order totals, amounts in cents."""

import math


def round_half_up(value):
    """Round a cents amount to the nearest whole cent, halves go up."""
    return math.floor(value + 0.5)
PY
cat > ledger/order.py <<'PY'
"""Order totals for the ledger."""

from ledger.money import round_half_up


def line_total(price, quantity):
    """Return the cents owed for one line item."""
    return price * quantity


def order_total(lines, discount_percent=0):
    """Return the cents owed for an order after its percentage discount."""
    subtotal = sum(line_total(price, quantity) for price, quantity in lines)
    discount = round_half_up(subtotal * discount_percent / 100)
    return subtotal - discount
PY
cat > tests/test_order.py <<'PY'
import unittest

from ledger.order import line_total, order_total


class OrderTotalTest(unittest.TestCase):
    def test_line_total_multiplies_price_by_quantity(self):
        self.assertEqual(line_total(250, 4), 1000)

    def test_order_total_without_discount(self):
        self.assertEqual(order_total([(100, 2), (50, 1)]), 250)

    def test_order_total_applies_discount(self):
        self.assertEqual(order_total([(350, 3)], 5), 997)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
GIT_AUTHOR_DATE=2026-06-01T09:00:00Z GIT_COMMITTER_DATE=2026-06-01T09:00:00Z git commit -q -m "chore: seed repo"
git tag v1.2

# Edit helper: replaces exactly one occurrence of the old text, or fails.
edit() {
  python3 -I -c '
import sys
path, old, new = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path, encoding="utf-8") as handle:
    text = handle.read()
if text.count(old) != 1:
    sys.exit("edit: expected one match of the old text in " + path)
with open(path, "w", encoding="utf-8") as handle:
    handle.write(text.replace(old, new))
' "$1" "$2" "$3"
}

n=0
commit() {
  n=$((n + 1))
  stamp=$(printf '2026-06-01T10:%02d:00Z' "$n")
  GIT_AUTHOR_DATE="$stamp" GIT_COMMITTER_DATE="$stamp" git commit -q -a -m "$1"
}

edit ledger/order.py 'def line_total(price, quantity):' 'def line_total(unit_price, quantity):'
edit ledger/order.py '    return price * quantity' '    return unit_price * quantity'
commit "refactor: rename the line price argument"

edit ledger/order.py '    """Return the cents owed for an order after its percentage discount."""' '    """Return the cents owed for an order after its percentage discount.

    The discount is rounded to whole cents before it is taken off.
    """'
commit "docs: note the discount rounding in the order total docstring"

edit ledger/order.py '    subtotal = sum(line_total(price, quantity) for price, quantity in lines)' '    if not lines:
        return 0
    subtotal = sum(line_total(price, quantity) for price, quantity in lines)'
commit "feat: accept an empty order"

edit ledger/order.py '    subtotal = sum(line_total(price, quantity) for price, quantity in lines)' '    subtotal = sum(
        line_total(price, quantity) for price, quantity in lines
    )'
commit "style: wrap the subtotal line"

edit ledger/money.py '    """Round a cents amount to the nearest whole cent, halves go up."""' '    """Round a cents amount to the nearest whole cent, halves go up.

    Used for discounts, which are the only fractional amounts in an order.
    """'
commit "docs: describe the money helper"

edit ledger/order.py 'def order_total(lines, discount_percent=0):' 'def order_total(lines, discount_percent=0, shipping=0):'
edit ledger/order.py '    return subtotal - discount' '    return subtotal - discount + shipping'
commit "feat: add a shipping charge defaulting to zero"

edit ledger/money.py 'import math


def round_half_up' 'def round_half_up'
edit ledger/money.py '    return math.floor(value + 0.5)' '    return round(value)'
commit "cleanup: tidy rounding"

sed -i 's/subtotal/items_total/g' ledger/order.py
commit "refactor: name the items total"

edit ledger/order.py 'def order_total(lines, discount_percent=0, shipping=0):' 'def order_total(lines, discount_percent=0, shipping=0, tax_percent=0):'
edit ledger/order.py '    return items_total - discount + shipping' '    taxable = items_total - discount
    tax = round_half_up(taxable * tax_percent / 100)
    return taxable + tax + shipping'
commit "feat: add a tax rate defaulting to zero"

edit ledger/money.py '"""Money helpers for order totals, amounts in cents."""' '"""Money helpers for order totals.

All amounts are whole cents.
"""'
commit "docs: say what amounts the money helpers take"

edit ledger/order.py '    """Return the cents owed for one line item."""' '    """Return the cents owed for one line item of an order."""'
commit "docs: name the order in the line total docstring"

edit ledger/order.py 'def line_total(unit_price, quantity):' '__all__ = ["line_total", "order_total"]


def line_total(unit_price, quantity):'
commit "chore: list the public names of the order module"

printf '\nCURRENCY = "USD"\n' >> ledger/order.py
commit "feat: add the currency code constant"

edit ledger/money.py 'def round_half_up(value):' 'def round_half_up(amount):'
edit ledger/money.py '    return round(value)' '    return round(amount)'
commit "refactor: rename the rounding parameter"
