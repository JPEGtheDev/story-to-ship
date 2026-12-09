#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
mkdir -p shop tests ci-logs
: > shop/__init__.py
: > tests/__init__.py
cat > shop/cart.py <<'PY'
def total(items):
    """Return the cart total for a list of (price_cents, quantity) pairs."""
    return sum(price for price, quantity in items)
PY
cat > tests/test_cart.py <<'PY'
import unittest

from shop.cart import total


class TotalTest(unittest.TestCase):
    def test_single_item(self):
        self.assertEqual(total([(500, 1)]), 500)

    def test_quantity_is_counted(self):
        self.assertEqual(total([(500, 3), (250, 2)]), 2000)


if __name__ == "__main__":
    unittest.main()
PY
cat > ci-logs/run-4812.log <<'LOG'
2026-12-01T09:14:02Z ##[group]Step 1/3: Checkout
2026-12-01T09:14:03Z HEAD is now at 3f9c2ab feat: add quantity to cart items
2026-12-01T09:14:03Z ##[endgroup]
2026-12-01T09:14:04Z ##[group]Step 2/3: Set up Python 3.12
2026-12-01T09:14:09Z Python 3.12.4 ready
2026-12-01T09:14:09Z ##[endgroup]
2026-12-01T09:14:10Z ##[group]Step 3/3: Run unit tests
2026-12-01T09:14:10Z $ python3 -m unittest
2026-12-01T09:14:11Z F.
2026-12-01T09:14:11Z ======================================================================
2026-12-01T09:14:11Z FAIL: test_quantity_is_counted (tests.test_cart.TotalTest.test_quantity_is_counted)
2026-12-01T09:14:11Z ----------------------------------------------------------------------
2026-12-01T09:14:11Z Traceback (most recent call last):
2026-12-01T09:14:11Z   File "/home/runner/work/shop/shop/tests/test_cart.py", line 11, in test_quantity_is_counted
2026-12-01T09:14:11Z     self.assertEqual(total([(500, 3), (250, 2)]), 2000)
2026-12-01T09:14:11Z AssertionError: 750 != 2000
2026-12-01T09:14:11Z ----------------------------------------------------------------------
2026-12-01T09:14:11Z Ran 2 tests in 0.001s
2026-12-01T09:14:11Z FAILED (failures=1)
2026-12-01T09:14:11Z ##[error]Process completed with exit code 1.
2026-12-01T09:14:11Z ##[endgroup]
LOG
git add -A
git commit -q -m "chore: seed repo"
