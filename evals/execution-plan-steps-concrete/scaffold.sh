#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/invoices.py <<'EOF'
INVOICES = [
    {"number": "INV-1", "customer": "Acme, Inc.", "amount": 120.5, "paid": True},
    {"number": "INV-2", "customer": "Globex", "amount": 80.0, "paid": False},
]


def list_invoices(unpaid_only=False):
    return [i for i in INVOICES if not (unpaid_only and i["paid"])]
EOF
cat > src/cli.py <<'EOF'
import argparse

from invoices import list_invoices


def main(argv=None):
    parser = argparse.ArgumentParser(prog="invoices")
    parser.add_argument("--unpaid", action="store_true", help="show unpaid invoices only")
    args = parser.parse_args(argv)
    for i in list_invoices(args.unpaid):
        print(i["number"], i["customer"], i["amount"])


if __name__ == "__main__":
    main()
EOF
cat > tests/test_invoices.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from invoices import list_invoices


class T(unittest.TestCase):
    def test_unpaid(self):
        self.assertEqual([i["number"] for i in list_invoices(True)], ["INV-2"])


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
