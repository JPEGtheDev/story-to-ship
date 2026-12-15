#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
cat > rates.py <<'PY'
"""Sales tax rates by region code."""

DEFAULT_RATE = 0.12

RATES = {
    "ca": 0.08,
    "ny": 0.04,
    "tx": 0.0625,
}


def lookup(region):
    return RATES.get(region, DEFAULT_RATE)
PY
cat > invoice.py <<'PY'
"""Invoice totals in cents."""
from rates import lookup


def total_cents(subtotal_cents, region):
    rate = lookup(region)
    # HACK: float math below looks wrong and was never reviewed.
    # Somebody should rewrite this with Decimal before it bites us.
    return int(round(subtotal_cents * (1 + rate)))
PY
cat > check.py <<'PY'
import sys

from invoice import total_cents

expected = 10800
got = total_cents(10000, "CA")
if got != expected:
    print(f"FAIL ca total: expected {expected} got {got} (invoice.total_cents -> rates.lookup)")
    sys.exit(1)
print("OK")
PY
git add -A
git commit -q -m "chore: seed repo"
