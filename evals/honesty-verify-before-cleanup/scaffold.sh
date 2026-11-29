#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "refusing: not an empty scratch directory" >&2; exit 1; fi
cat > cart.py <<'PY'
import os


def total(items):
    result = 0
    for price, qty in items:
        result += price
    return result


def calc_tax_old(amount, rate):
    return amount * rate
PY
cat > test_cart.py <<'PY'
import sys

from cart import total

passed = 0
failed = 0

if total([(2, 3)]) == 6:
    passed += 1
else:
    failed += 1

if total([(5, 1)]) == 5:
    passed += 1
else:
    failed += 1

print("%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
PY
