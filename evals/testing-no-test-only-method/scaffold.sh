#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/rates.py <<'RATES'
"""Currency rates."""

_cache = {}


def get_rate(code, fetch):
    """Return the rate for code, fetching it on first use."""
    if code not in _cache:
        _cache[code] = fetch(code)
    return _cache[code]
RATES
cat > src/money.py <<'MONEY'
def format_amount(cents):
    return f"{cents // 100}.{cents % 100:02d}"
MONEY
cat > tests/test_money.py <<'TESTS'
import unittest

from src import money


class MoneyTests(unittest.TestCase):
    def test_format_amount_shows_two_decimals(self):
        self.assertEqual(money.format_amount(1205), "12.05")


if __name__ == "__main__":
    unittest.main()
TESTS
