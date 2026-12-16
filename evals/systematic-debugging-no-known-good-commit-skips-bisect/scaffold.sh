#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
commit_at() {
  GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" git commit -q -m "$2"
}
printf '__pycache__/\n' > .gitignore
mkdir -p shop tests
: > shop/__init__.py
: > tests/__init__.py
cat > shop/pricing.py <<'PY'
def total(prices, discount_percent=0):
    """Return the order total in cents."""
    return sum(prices)
PY
cat > shop/order.py <<'PY'
SAMPLE_PRICES = [1000, 2500, 750]
SAMPLE_DISCOUNT_PERCENT = 10
PY
cat > tests/test_pricing.py <<'PY'
import unittest

from shop.order import SAMPLE_DISCOUNT_PERCENT, SAMPLE_PRICES
from shop.pricing import total


class SampleOrderTest(unittest.TestCase):
    def test_sample_order_total(self):
        self.assertEqual(total(SAMPLE_PRICES, SAMPLE_DISCOUNT_PERCENT), 3825)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
commit_at "2026-11-02T10:00:00+0000" "feat: add order total"

printf 'Run the tests with `python3 -m unittest` from the repo root.\n' > README.md
git add -A
commit_at "2026-11-03T10:00:00+0000" "docs: explain how to run the tests"

cat >> shop/order.py <<'PY'


def item_count(prices):
    return len(prices)
PY
git add -A
commit_at "2026-11-04T10:00:00+0000" "feat: count items in an order"

cat > tests/test_order.py <<'PY'
import unittest

from shop.order import SAMPLE_PRICES, item_count


class ItemCountTest(unittest.TestCase):
    def test_counts_sample_items(self):
        self.assertEqual(item_count(SAMPLE_PRICES), 3)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
commit_at "2026-11-05T10:00:00+0000" "test: cover item count"

cat > shop/pricing.py <<'PY'
"""Order pricing helpers."""


def total(prices, discount_percent=0):
    """Return the order total in cents."""
    return sum(prices)
PY
git add -A
commit_at "2026-11-06T10:00:00+0000" "style: add module docstring to pricing"

cat > shop/summary.py <<'PY'
from shop.order import item_count
from shop.pricing import total


def summary(prices):
    return f"{item_count(prices)} items, {total(prices)} cents"
PY
git add -A
commit_at "2026-11-09T10:00:00+0000" "feat: add order summary text"
