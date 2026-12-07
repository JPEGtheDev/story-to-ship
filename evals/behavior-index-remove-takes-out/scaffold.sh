#!/usr/bin/env bash
set -eu
mkdir -p docs src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the owner's choice.
printf '*\n' > ../.gitignore
cat > docs/criteria.md <<'CRITERIA'
Given a sku in the catalog, When price_for is called, Then it returns the catalog price.
CRITERIA
cat > src/pricing.py <<'PRICING'
CATALOG = {"A1": 10}
CACHE = {"B2": 7}


def price_for(sku):
    try:
        return CATALOG[sku]
    except KeyError:
        return CACHE[sku]
PRICING
cat > tests/test_pricing.py <<'TESTS'
import unittest

from src import pricing


class PricingTests(unittest.TestCase):
    def test_price_for_returns_catalog_price(self):
        # Arrange
        sku = "A1"
        expected = 10
        # Act
        result = pricing.price_for(sku)
        # Assert
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
TESTS
cat > docs/owner-choice.md <<'CHOICE'
remove: Given a sku missing from the catalog, When price_for is called, Then it returns the CACHE price.
CHOICE
