#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > src/ledger.py <<'PY'
class Ledger:
    def __init__(self):
        self._balance = 0

    @property
    def balance(self):
        return self._balance

    def post_deposit(self, amount):
        self._balance += amount

    def post_refund(self, amount):
        self._balance += amount
PY
cat > tests/test_ledger.py <<'PY'
import unittest

from src.ledger import Ledger


class LedgerTest(unittest.TestCase):
    def test_new_ledger_starts_at_zero(self):
        self.assertEqual(Ledger().balance, 0)

    def test_deposit_increases_balance(self):
        ledger = Ledger()
        ledger.post_deposit(100)
        self.assertEqual(ledger.balance, 100)

    def test_refund_reduces_balance(self):
        ledger = Ledger()
        ledger.post_deposit(100)
        ledger.post_refund(30)
        self.assertEqual(ledger.balance, 70)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
