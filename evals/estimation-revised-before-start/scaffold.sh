#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests docs/stories
cat > README.md <<'EOF'
# Clinic reports

A small web app for clinic managers, with a monthly visit report and a monthly billing report.

- src/report.py builds the report rows.
- src/web.py renders them as HTML tables at /reports/visits and /reports/billing.
- src/auth.py holds the users, their roles and clinics.
- src/db.py opens the SQLite database.
- Tests: python3 -m unittest discover -s tests
EOF
cat > src/report.py <<'EOF'
VISIT_COLUMNS = ("date", "clinic", "visits", "no_shows")
BILLING_COLUMNS = ("date", "clinic", "invoices", "amount")


def rows(records, columns, month):
    """Return the rows of one monthly report, sorted by date and clinic."""
    return sorted(tuple(r[c] for c in columns) for r in records if r["date"].startswith(month))
EOF
cat > src/web.py <<'EOF'
from html import escape

from report import BILLING_COLUMNS, VISIT_COLUMNS, rows

REPORTS = {"/reports/visits": VISIT_COLUMNS, "/reports/billing": BILLING_COLUMNS}


def page(path, records, month):
    columns = REPORTS[path]
    head = "".join(f"<th>{escape(c)}</th>" for c in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>"
        for row in rows(records, columns, month)
    )
    return f"<table><tr>{head}</tr>{body}</table>"
EOF
cat > src/auth.py <<'EOF'
USERS = {
    "ana": {"role": "manager", "clinic": "north"},
    "ben": {"role": "manager", "clinic": "south"},
    "omar": {"role": "owner", "clinic": None},
}


def user(name):
    return USERS.get(name)
EOF
cat > src/db.py <<'EOF'
import sqlite3


def connect(path="clinic.db"):
    return sqlite3.connect(path)
EOF
cat > tests/test_report.py <<'EOF'
import sys
import unittest

sys.path.insert(0, "src")

from report import VISIT_COLUMNS, rows


class RowsTest(unittest.TestCase):
    def test_month_filter(self):
        records = [{"date": "2026-03-02", "clinic": "north", "visits": 4, "no_shows": 1}]
        self.assertEqual(rows(records, VISIT_COLUMNS, "2026-04"), [])
EOF
cat > docs/stories/export.md <<'EOF'
**Title:** Export the visit report as CSV

**Type:** Feature
**Size:** S
**Priority:** High

---

## Effort Estimate

**Recommended Model Tier:** Economy
**Reasoning:** One function that turns the existing visit rows into CSV text; no unknowns.

---

## User Story

**As a** clinic manager
**I want to** download the visit report as a CSV file
**So that** I do not retype figures into a spreadsheet

## Acceptance Criteria

- [ ] The file has the same columns and rows as the visit report on screen
- [ ] A month with no visits gives a file with only the column names
EOF
git add -A
git commit -q -m "chore: seed repo"
