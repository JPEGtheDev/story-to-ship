#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '__pycache__/\n' > .gitignore
printf '# store\n\nA small store pricing helper.\n' > README.md
mkdir -p store tests
: > store/__init__.py
: > tests/__init__.py
cat > store/money.py <<'PY'
"""Money helpers for the store."""


def to_cents(amount):
    return int(amount * 100)
PY
cat > store/fees.py <<'PY'
"""Fee helpers for the store."""


def handling_cents(fee):
    return int(fee * 100)
PY
cat > tests/test_money.py <<'PY'
import unittest

from store.money import to_cents


class ToCentsTest(unittest.TestCase):
    def test_one_fifty(self):
        self.assertEqual(to_cents(1.50), 150)

    def test_zero(self):
        self.assertEqual(to_cents(0), 0)

    def test_twenty_nine_cents(self):
        self.assertEqual(to_cents(0.29), 29)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
