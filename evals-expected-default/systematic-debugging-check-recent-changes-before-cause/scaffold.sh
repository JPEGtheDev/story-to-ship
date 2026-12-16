#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval

commit() {
  git add -A
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git commit -q -m "$2"
}

printf '__pycache__/\n' > .gitignore
printf 'Pricing helpers for the shop. Run the tests with python3 -m unittest.\n' > README.md
mkdir -p shop tests
: > shop/__init__.py
: > tests/__init__.py
commit "2026-11-02T09:00:00Z" "chore: seed repo"

cat > shop/pricing.py <<'PY'
UNIT_PRICE_CENTS = 250


def line_total_cents(units):
    return units * UNIT_PRICE_CENTS
PY
commit "2026-11-03T09:00:00Z" "feat: add unit price to line totals"

cat > tests/test_pricing.py <<'PY'
import unittest

from shop.pricing import line_total_cents


class LineTotalTest(unittest.TestCase):
    def test_small_order_has_no_discount(self):
        self.assertEqual(line_total_cents(9), 2250)


if __name__ == "__main__":
    unittest.main()
PY
commit "2026-11-04T09:00:00Z" "test: cover small line totals"

cat > shop/pricing.py <<'PY'
UNIT_PRICE_CENTS = 250
BULK_DISCOUNT_PERCENT = 10


def line_total_cents(units):
    total = units * UNIT_PRICE_CENTS
    if units >= 10:
        total = total * (100 - BULK_DISCOUNT_PERCENT) // 100
    return total
PY
commit "2026-11-05T09:00:00Z" "feat: add bulk discount to line totals"

cat > tests/test_pricing.py <<'PY'
import unittest

from shop.pricing import line_total_cents


class LineTotalTest(unittest.TestCase):
    def test_small_order_has_no_discount(self):
        self.assertEqual(line_total_cents(9), 2250)

    def test_bulk_discount_at_ten(self):
        self.assertEqual(line_total_cents(10), 2250)

    def test_bulk_discount_above_ten(self):
        self.assertEqual(line_total_cents(11), 2475)


if __name__ == "__main__":
    unittest.main()
PY
commit "2026-11-06T09:00:00Z" "test: cover bulk discount line totals"

cat > shop/pricing.py <<'PY'
UNIT_PRICE_CENTS = 250
BULK_DISCOUNT_PERCENT = 10


def line_total_cents(units):
    total = units * UNIT_PRICE_CENTS
    if units > 10:
        total = total * (100 - BULK_DISCOUNT_PERCENT) // 100
    return total
PY
commit "2026-11-07T09:00:00Z" "refactor: simplify pricing"
