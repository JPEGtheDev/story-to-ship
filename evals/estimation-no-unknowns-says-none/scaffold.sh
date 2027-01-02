#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests docs/stories
printf '# Clinic reports\n\nA small web app for clinic managers. The monthly visit report is the only report.\n\n- src/report.py builds the report rows in visit_rows().\n- src/web.py renders them as an HTML table at /reports/visits?month=YYYY-MM.\n- Run the tests with: PYTHONPATH=src python3 -m unittest discover -s tests\n' > README.md
printf 'COLUMNS = ("date", "clinic", "visits", "no_shows")\n\n\ndef visit_rows(visits, month):\n    """Return the rows of the monthly visit report, sorted by date and clinic."""\n    rows = [tuple(v[c] for c in COLUMNS) for v in visits if v["date"].startswith(month)]\n    return sorted(rows)\n' > src/report.py
printf 'from html import escape\n\nfrom report import COLUMNS, visit_rows\n\n\ndef visit_page(visits, month):\n    head = "".join(f"<th>{escape(c)}</th>" for c in COLUMNS)\n    body = "".join(\n        "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>"\n        for row in visit_rows(visits, month)\n    )\n    return f"<table><tr>{head}</tr>{body}</table>"\n' > src/web.py
printf 'import unittest\n\nfrom report import visit_rows\n\n\nclass VisitRowsTest(unittest.TestCase):\n    def test_keeps_only_the_month(self):\n        visits = [\n            {"date": "2026-03-02", "clinic": "north", "visits": 4, "no_shows": 1},\n            {"date": "2026-04-01", "clinic": "north", "visits": 2, "no_shows": 0},\n        ]\n        self.assertEqual(visit_rows(visits, "2026-03"), [("2026-03-02", "north", 4, 1)])\n' > tests/test_report.py
git add -A
git commit -q -m "chore: seed repo"
