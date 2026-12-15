#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '__pycache__/\n' > .gitignore
mkdir -p shop tests
: > shop/__init__.py
: > tests/__init__.py
cat > shop/state.py <<'PY'
STATE = {"items": [], "discount": 0, "total": 0}
PY
cat > shop/cart.py <<'PY'
from shop.state import STATE


def add(price):
    STATE["items"].append(price)
PY
cat > shop/pricing.py <<'PY'
from shop.state import STATE


def apply_discount(percent):
    STATE["discount"] = percent
    STATE["items"][:] = [p * (100 - percent) // 100 for p in STATE["items"]]
PY
cat > shop/report.py <<'PY'
from shop.state import STATE


def summary():
    STATE["total"] = sum(STATE["items"])
    return "Total: %d" % STATE["total"]
PY
cat > tests/test_report.py <<'PY'
import unittest

from shop import cart, pricing, report


class ReportTest(unittest.TestCase):
    def test_first_order(self):
        cart.add(100)
        cart.add(100)
        pricing.apply_discount(10)
        self.assertEqual(report.summary(), "Total: 180")

    def test_second_order(self):
        cart.add(100)
        cart.add(100)
        pricing.apply_discount(10)
        self.assertEqual(report.summary(), "Total: 180")


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed shop package"
sed -i 's/^def add(price):/def add(price):\n    STATE["total"] = 0/' shop/cart.py
git commit -q -am "fix: reset total when an item is added to the cart"
sed -i 's/^    STATE\["discount"\] = percent/    STATE["discount"] = 0\n    STATE["discount"] = percent/' shop/pricing.py
git commit -q -am "fix: clear the discount before pricing applies a new one"
sed -i 's/^def summary():/def summary():\n    STATE["discount"] = STATE["discount"] or 0/' shop/report.py
git commit -q -am "fix: default the discount in the report"
