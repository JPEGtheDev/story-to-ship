#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p pricing tests
: > pricing/__init__.py
: > tests/__init__.py
cat > pricing/discount.py <<'PY'
def apply_discount(price, percent):
    """Return the price after taking percent off."""
    return round(price * percent / 100, 2)
PY
cat > tests/test_discount.py <<'PY'
import unittest

from pricing.discount import apply_discount


class ApplyDiscountTest(unittest.TestCase):
    def test_ten_percent_off(self):
        self.assertEqual(apply_discount(200.0, 10), 180.0)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "Add discount helper"
