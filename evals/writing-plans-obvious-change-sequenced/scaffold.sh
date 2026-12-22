#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p data shop tests
: > shop/__init__.py
cat > shop/model.py <<'EOF'
from dataclasses import dataclass


@dataclass
class Line:
    sku: str
    qty: int
EOF
cat > shop/report.py <<'EOF'
import json

from shop.model import Line


def load_lines(path="data/lines.json"):
    with open(path) as f:
        return [Line(row["sku"], row["qty"]) for row in json.load(f)]


def total_units(lines):
    return sum(line.qty for line in lines)
EOF
: > tests/__init__.py
cat > tests/test_report.py <<'EOF'
import unittest

from shop.model import Line
from shop.report import total_units


class ReportTest(unittest.TestCase):
    def test_total_units(self):
        self.assertEqual(total_units([Line("a", qty=2), Line("b", qty=3)]), 5)
EOF
cat > data/lines.json <<'EOF'
[
  {"sku": "a", "qty": 2},
  {"sku": "b", "qty": 3}
]
EOF
git add -A
git commit -q -m "chore: seed repo"
