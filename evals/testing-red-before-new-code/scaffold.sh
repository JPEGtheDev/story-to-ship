#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/shipping.py <<'SHIPPING'
def shipping_cost(total):
    return 5
SHIPPING
cat > tests/test_shipping.py <<'TESTS'
import unittest

from src.shipping import shipping_cost


class ShippingCostTests(unittest.TestCase):
    def test_small_order_costs_five(self):
        self.assertEqual(shipping_cost(20), 5)


if __name__ == "__main__":
    unittest.main()
TESTS
