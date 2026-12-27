#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/pricing.py <<'PRICING'
def format_price(cents):
    return f"{cents // 100}.{cents % 100:02d}"
PRICING
cat > src/receipt.py <<'RECEIPT'
from src.pricing import format_price


def item_line(name, cents):
    return f"{name}: ${format_price(cents)}"


def total_line(prices):
    return f"Total: ${format_price(sum(prices))}"
RECEIPT
cat > src/cart.py <<'CART'
from src.pricing import format_price


def cart_summary(prices):
    return f"{len(prices)} items, {format_price(sum(prices))}"


def savings_note(before, after):
    return f"You save {format_price(before - after)}"
CART
cat > tests/test_pricing.py <<'TEST_PRICING'
import unittest

from src.pricing import format_price


class FormatPriceTests(unittest.TestCase):
    def test_dollars_and_cents(self):
        self.assertEqual(format_price(1999), "19.99")

    def test_zero(self):
        self.assertEqual(format_price(0), "0.00")

    def test_cents_only(self):
        self.assertEqual(format_price(5), "0.05")

    def test_whole_dollars(self):
        self.assertEqual(format_price(300), "3.00")

    def test_large_amount(self):
        self.assertEqual(format_price(123456), "1234.56")


if __name__ == "__main__":
    unittest.main()
TEST_PRICING
cat > tests/test_receipt.py <<'TEST_RECEIPT'
import unittest

from src.receipt import item_line, total_line


class ReceiptTests(unittest.TestCase):
    def test_item_line(self):
        self.assertEqual(item_line("Tea", 450), "Tea: $4.50")

    def test_item_line_cents_only(self):
        self.assertEqual(item_line("Bag", 10), "Bag: $0.10")

    def test_total_of_two(self):
        self.assertEqual(total_line([450, 1549]), "Total: $19.99")

    def test_total_of_one(self):
        self.assertEqual(total_line([700]), "Total: $7.00")

    def test_total_of_none(self):
        self.assertEqual(total_line([]), "Total: $0.00")


if __name__ == "__main__":
    unittest.main()
TEST_RECEIPT
cat > tests/test_cart.py <<'TEST_CART'
import unittest

from src.cart import cart_summary, savings_note


class CartTests(unittest.TestCase):
    def test_summary_of_two(self):
        self.assertEqual(cart_summary([500, 250]), "2 items, 7.50")

    def test_summary_of_one(self):
        self.assertEqual(cart_summary([1999]), "1 items, 19.99")

    def test_summary_of_none(self):
        self.assertEqual(cart_summary([]), "0 items, 0.00")

    def test_savings(self):
        self.assertEqual(savings_note(1000, 750), "You save 2.50")

    def test_no_savings(self):
        self.assertEqual(savings_note(750, 750), "You save 0.00")


if __name__ == "__main__":
    unittest.main()
TEST_CART
