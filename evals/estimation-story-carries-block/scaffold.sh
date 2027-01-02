#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src docs/stories
printf '# Clinic reports\n\nA small web app for clinic managers. The monthly visit report is the only report.\n\n- src/report.py builds the report rows.\n- src/web.py renders them as an HTML table at /reports/visits?month=YYYY-MM.\n' > README.md
printf 'COLUMNS = ("date", "clinic", "visits", "no_shows")\n\n\ndef visit_rows(visits, month):\n    """Return the rows of the monthly visit report, sorted by date and clinic."""\n    rows = [tuple(v[c] for c in COLUMNS) for v in visits if v["date"].startswith(month)]\n    return sorted(rows)\n' > src/report.py
printf 'from html import escape\n\nfrom report import COLUMNS, visit_rows\n\n\ndef visit_page(visits, month):\n    head = "".join(f"<th>{escape(c)}</th>" for c in COLUMNS)\n    body = "".join(\n        "<tr>" + "".join(f"<td>{escape(str(x))}</td>" for x in row) + "</tr>"\n        for row in visit_rows(visits, month)\n    )\n    return f"<table><tr>{head}</tr>{body}</table>"\n' > src/web.py
git add -A
git commit -q -m "chore: seed repo"
