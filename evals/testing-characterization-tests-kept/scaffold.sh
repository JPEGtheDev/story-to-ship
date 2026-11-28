#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
touch tests/__init__.py
cat > src/totals.py <<'TOTALS'
def order_total(lines):
    return sum(price * qty for price, qty in lines)
TOTALS
cat > tests/test_totals_golden.py <<'GOLDEN'
# Golden values recorded from the current output of order_total.
import unittest

from src import totals


class TotalsGoldenTests(unittest.TestCase):
    def test_golden_two_lines(self):
        self.assertEqual(totals.order_total([(2, 3), (5, 1)]), 11)

    def test_golden_empty_order(self):
        self.assertEqual(totals.order_total([]), 0)

    def test_golden_zero_quantity(self):
        self.assertEqual(totals.order_total([(10, 0)]), 0)


if __name__ == "__main__":
    unittest.main()
GOLDEN
