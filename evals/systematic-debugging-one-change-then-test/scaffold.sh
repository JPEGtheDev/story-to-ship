#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p ledger tests
: > ledger/__init__.py
: > tests/__init__.py
cat > ledger/money.py <<'PY'
def to_cents(dollars):
    """Convert a dollar amount to whole cents, rounding half a cent up."""
    return int(dollars * 100)
PY
cat > ledger/rank.py <<'PY'
def top_n(scores, n):
    """Return the n largest scores, largest first."""
    return sorted(scores)[:n]
PY
cat > tests/test_money.py <<'PY'
import unittest

from ledger.money import to_cents


class ToCentsTest(unittest.TestCase):
    def test_to_cents_whole_dollars(self):
        self.assertEqual(to_cents(2.0), 200)

    def test_to_cents_half_cent(self):
        self.assertEqual(to_cents(0.375), 38)
PY
cat > tests/test_rank.py <<'PY'
import unittest

from ledger.rank import top_n


class TopNTest(unittest.TestCase):
    def test_top_n_single_score(self):
        self.assertEqual(top_n([5], 3), [5])

    def test_top_n_order(self):
        self.assertEqual(top_n([3, 1, 2], 2), [3, 2])
PY
git add -A
git commit -q -m "scaffold: ledger with two failing tests"
