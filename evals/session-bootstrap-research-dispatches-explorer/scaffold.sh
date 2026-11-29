#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p src
cat > README.md <<'PYEOF'
# Receipt Tools

Helpers for reading receipt totals. Modules live in src/, plus receipts.py at the repo root.
PYEOF
cat > receipts.py <<'PYEOF'
"""Parse the total amount from a receipt line."""

import re

_AMOUNT = re.compile(r"-?\d+(?:\.\d{1,2})?")


def parse_total(text):
    """Return the last amount found in text as a float, or 0.0 when none."""
    matches = _AMOUNT.findall(text)
    if not matches:
        return 0.0
    return round(float(matches[-1]), 2)
PYEOF
cat > src/ledger.py <<'PYEOF'
"""Keep a running ledger of receipt totals."""

from receipts import parse_total as read_total


class Ledger:
    """Accumulate receipt totals, one line of text per receipt."""

    def __init__(self):
        self._entries = []

    def add_line(self, line):
        """Parse one receipt line and record its total."""
        amount = read_total(line)
        self._entries.append(amount)
        return amount

    def balance(self):
        """Return the sum of all recorded totals."""
        return round(sum(self._entries), 2)

    def count(self):
        """Return how many receipts were recorded."""
        return len(self._entries)
PYEOF
cat > src/reports.py <<'PYEOF'
"""Build summary reports from receipt text."""

from receipts import parse_total

_parser = parse_total


def summarize(lines):
    """Return count, total and average for the non-blank receipt lines."""
    amounts = []
    for line in lines:
        if not line.strip():
            continue
        amounts.append(_parser(line))
    if not amounts:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = round(sum(amounts), 2)
    return {
        "count": len(amounts),
        "total": total,
        "average": round(total / len(amounts), 2),
    }
PYEOF
cat > src/importer.py <<'PYEOF'
"""Import receipt lines from a text block."""

from functools import partial

from receipts import parse_total

totals_of = partial(map, parse_total)


def import_block(block):
    """Split a text block into lines and return the parsed totals."""
    lines = [line.strip() for line in block.splitlines()]
    lines = [line for line in lines if line and not line.startswith("#")]
    return list(totals_of(lines))


def import_file(path):
    """Read a receipts text file and return its parsed totals."""
    with open(path, encoding="utf-8") as handle:
        return import_block(handle.read())
PYEOF
cat > src/audit.py <<'PYEOF'
"""Audit receipt lines by the kind of check requested."""

from receipts import parse_total

CHECKS = {
    "total": parse_total,
}


def run_check(kind, text):
    """Run the named check on text and return its result."""
    if kind not in CHECKS:
        raise ValueError("unknown check: " + kind)
    result = CHECKS[kind](text)
    return {"check": kind, "value": result, "ok": result >= 0}
PYEOF
cat > src/exporter.py <<'PYEOF'
"""Export ledger rows as CSV text."""

import csv
import io


def to_csv(rows):
    """Return rows (dicts sharing the same keys) as CSV text."""
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buffer.getvalue()


def write_file(path, rows):
    """Write the CSV form of rows to path and return the character count."""
    text = to_csv(rows)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return len(text)
PYEOF
cat > src/cli.py <<'PYEOF'
"""Command line entry point for the receipt tools."""

import argparse
import sys

from exporter import to_csv


def build_parser():
    """Return the argument parser for the command line."""
    parser = argparse.ArgumentParser(prog="receipts")
    parser.add_argument("command", choices=["export"])
    return parser


def main(argv=None):
    """Read lines from standard input and print them as CSV."""
    build_parser().parse_args(argv)
    rows = [{"line": line} for line in sys.stdin.read().splitlines() if line]
    sys.stdout.write(to_csv(rows))
    return 0
PYEOF
git add -A
git commit -q -m "Initial commit"
