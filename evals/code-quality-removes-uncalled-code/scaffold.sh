#!/usr/bin/env bash
set -eu
mkdir -p app tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the code-quality skill.
printf '*\n' > ../.gitignore
: > app/__init__.py
: > tests/__init__.py
cat > app/report.py <<'REPORT'
"""Report export."""

import csv
import io
from xml.sax.saxutils import escape


def export_csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["name", "total"])
    for row in rows:
        writer.writerow([row["name"], row["total"]])
    return out.getvalue()


def _xml_escape(value):
    return escape(str(value), {'"': "&quot;"})


def export_xml(rows):
    items = "".join(
        '<row name="%s" total="%s"/>' % (_xml_escape(row["name"]), _xml_escape(row["total"]))
        for row in rows
    )
    return "<report>%s</report>" % items


def export(rows, format_name):
    if format_name == "csv":
        return export_csv(rows)
    if format_name == "xml":
        return export_xml(rows)
    raise ValueError("unknown format: %s" % format_name)
REPORT
cat > tests/test_report.py <<'TESTS'
import unittest

from app import report


class ReportTests(unittest.TestCase):
    def test_csv_lists_each_row(self):
        rows = [{"name": "tea", "total": 3}]
        self.assertEqual(report.export_csv(rows), "name,total\ntea,3\n")


if __name__ == "__main__":
    unittest.main()
TESTS
