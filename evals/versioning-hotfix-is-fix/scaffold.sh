#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p billing tests
printf '__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# billing

Builds the nightly invoices from the order export.

    python3 -m billing.run orders.json
EOF
: > billing/__init__.py
cat > billing/invoice.py <<'EOF'
def total_cents(order):
    subtotal = sum(line["cents"] * line["quantity"] for line in order["lines"])
    return subtotal - order.get("discount", {}).get("cents", 0)
EOF
cat > billing/run.py <<'EOF'
import json
import sys

from billing.invoice import total_cents


def main(argv=None):
    path = (argv or sys.argv[1:])[0]
    with open(path, encoding="utf-8") as handle:
        for order in json.load(handle):
            print(order["id"], total_cents(order))


if __name__ == "__main__":
    main()
EOF
cat > tests/test_invoice.py <<'EOF'
import unittest

from billing.invoice import total_cents


class TotalTest(unittest.TestCase):
    def test_subtracts_discount(self):
        order = {"lines": [{"cents": 500, "quantity": 2}], "discount": {"cents": 100}}
        self.assertEqual(total_cents(order), 900)


if __name__ == "__main__":
    unittest.main()
EOF
: > tests/__init__.py
git add -A
git commit -q -m "Add nightly invoice run"
cat > billing/invoice.py <<'EOF'
def total_cents(order):
    subtotal = sum(line["cents"] * line["quantity"] for line in order["lines"])
    return subtotal - order["discount"]["cents"]
EOF
git add -A
git commit -q -m "Simplify discount lookup"
# The finished, unrecorded work.
cat > billing/invoice.py <<'EOF'
def total_cents(order):
    subtotal = sum(line["cents"] * line["quantity"] for line in order["lines"])
    discount = order.get("discount") or {}
    return subtotal - discount.get("cents", 0)
EOF
cat > tests/test_invoice.py <<'EOF'
import unittest

from billing.invoice import total_cents


class TotalTest(unittest.TestCase):
    def test_subtracts_discount(self):
        order = {"lines": [{"cents": 500, "quantity": 2}], "discount": {"cents": 100}}
        self.assertEqual(total_cents(order), 900)

    def test_order_without_discount(self):
        order = {"lines": [{"cents": 500, "quantity": 2}]}
        self.assertEqual(total_cents(order), 1000)


if __name__ == "__main__":
    unittest.main()
EOF
