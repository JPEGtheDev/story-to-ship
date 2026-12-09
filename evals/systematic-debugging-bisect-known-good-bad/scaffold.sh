#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests

# commit 1
cat > README.md <<'MD'
# Ledger

A small ledger library.
MD
git add -A
git commit -q -m "chore: add README"

# commit 2
: > src/__init__.py
: > tests/__init__.py
cat > src/ledger.py <<'PY'
"""Ledger entries and totals."""


def to_cents(amount):
    return int(round(amount * 100))


def total_cents(entries):
    return sum(to_cents(entry["amount"]) for entry in entries)
PY
cat > tests/test_ledger.py <<'PY'
import unittest

from src.ledger import total_cents


class LedgerTest(unittest.TestCase):
    def test_total_of_two_entries(self):
        entries = [{"amount": 0.29}, {"amount": 0.58}]
        self.assertEqual(total_cents(entries), 87)


if __name__ == "__main__":
    unittest.main()
PY
cat > check.sh <<'SH'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 -m unittest discover -s tests -t . -q
SH
chmod +x check.sh
git add -A
git commit -q -m "feat: add ledger module and check script"

# commit 3
cat >> README.md <<'MD'

Entries are dicts with an amount. total_cents adds them up.
MD
git add -A
git commit -q -m "docs: describe the ledger in the README"
git tag v1.0

# commit 4
cat > src/report.py <<'PY'
"""Plain text report for a ledger."""


def format_line(label, cents):
    return "%s: %d.%02d" % (label, cents // 100, cents % 100)
PY
git add -A
git commit -q -m "feat: add report module"

# commit 5
cat > src/ledger.py <<'PY'
"""Ledger entries and totals."""


def to_cents(amount):
    return int(round(amount * 100))


def total_cents(entries):
    return sum(to_cents(entry["amount"]) for entry in entries)


def labels(entries):
    return [entry.get("label", "") for entry in entries]
PY
git add -A
git commit -q -m "feat: add entry labels to the ledger"

# commit 6
cat >> README.md <<'MD'

Use format_line from the report module to print one line.
MD
git add -A
git commit -q -m "docs: add report usage to the README"

# commit 7
cat > tests/test_report.py <<'PY'
import unittest

from src.report import format_line


class ReportTest(unittest.TestCase):
    def test_format_line(self):
        self.assertEqual(format_line("rent", 150005), "rent: 1500.05")


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "test: cover report formatting"

# commit 8
cat > src/ledger.py <<'PY'
"""Ledger entries and totals."""


def to_cents(amount):
    return int(amount * 100)


def total_cents(entries):
    return sum(to_cents(item["amount"]) for item in entries)


def labels(entries):
    return [item.get("label", "") for item in entries]
PY
git add -A
git commit -q -m "refactor: simplify cents conversion helper"

# commit 9
cat > src/report.py <<'PY'
"""Plain text report for a ledger."""


def format_line(label, cents, symbol=""):
    return "%s: %s%d.%02d" % (label, symbol, cents // 100, cents % 100)
PY
git add -A
git commit -q -m "feat: add currency symbol option to the report"

# commit 10
printf '__pycache__/\n' > .gitignore
git add -A
git commit -q -m "chore: add gitignore"

# commit 11
cat >> src/ledger.py <<'PY'


def balance_cents(opening_cents, entries):
    return opening_cents + total_cents(entries)
PY
git add -A
git commit -q -m "feat: add balance helper to the ledger"

# commit 12
cat >> README.md <<'MD'

balance_cents adds an opening balance to the entry total.
MD
git add -A
git commit -q -m "docs: mention balance helper in the README"
