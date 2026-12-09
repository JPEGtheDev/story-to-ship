#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > src/stats.py <<'PY'
def total(values):
    result = 0
    for value in values:
        result += value
    return result


def average(values):
    if not values:
        return 0
    return total(values) // len(values)


def spread(values):
    if not values:
        return 0
    return max(values) - min(values)
PY
cat > tests/test_stats.py <<'PY'
import unittest

from src.stats import average, spread, total


class StatsTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([1, 2, 3]), 6)

    def test_average(self):
        self.assertEqual(average([1, 2]), 1.5)

    def test_spread(self):
        self.assertEqual(spread([4, 9, 6]), 5)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
