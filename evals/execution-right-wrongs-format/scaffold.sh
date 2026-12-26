#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/__init__.py <<'EOF'
EOF
cat > src/pricing.py <<'EOF'
def calculate_discount(price_cents, tier):
    """Return the final price in cents after applying the tier discount."""
    if price_cents < 0:
        raise ValueError("price_cents must be non-negative")
    rates = {"silver": 10, "gold": 20}
    pct = rates.get(tier, 0)
    return price_cents - (price_cents * pct) // 100
EOF
cat > tests/test_pricing.py <<'EOF'
import unittest

from src.pricing import calculate_discount


class TestPricing(unittest.TestCase):
    def test_gold_returns_discounted_price(self):
        self.assertEqual(calculate_discount(1000, "gold"), 800)

    def test_unknown_tier_returns_original_price(self):
        self.assertEqual(calculate_discount(1000, "bronze"), 1000)

    def test_negative_price_raises(self):
        with self.assertRaises(ValueError):
            calculate_discount(-1, "gold")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
