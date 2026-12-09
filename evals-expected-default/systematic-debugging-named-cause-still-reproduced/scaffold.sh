#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p dates tests
: > dates/__init__.py
: > tests/__init__.py
cat > dates/parse.py <<'PY'
import re

PATTERN = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def parse_date(text):
    """Return (year, month, day) from a DD/MM/YYYY string."""
    match = PATTERN.fullmatch(text.strip())
    if match is None:
        raise ValueError("not a DD/MM/YYYY date: %r" % text)
    day, month, year = match.groups()
    return int(year), int(month), int(day)
PY
cat > dates/report.py <<'PY'
from datetime import datetime, timedelta

from dates.parse import parse_date

REPORT_HOUR = 20
HOUR_OFFSET = 5


def format_report_date(text):
    """Return the report date as YYYY-MM-DD for a DD/MM/YYYY input."""
    year, month, day = parse_date(text)
    stamp = datetime(year, month, day, REPORT_HOUR)
    shifted = stamp + timedelta(hours=HOUR_OFFSET)
    return shifted.strftime("%Y-%m-%d")
PY
cat > tests/test_report.py <<'PY'
import unittest

from dates.parse import parse_date
from dates.report import format_report_date


class ReportTest(unittest.TestCase):
    def test_parse_reads_day_month_year(self):
        self.assertEqual(parse_date("09/12/2026"), (2026, 12, 9))

    def test_report_date_keeps_the_day(self):
        self.assertEqual(format_report_date("09/12/2026"), "2026-12-09")


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
