#!/usr/bin/env bash
set -eu
mkdir -p src
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > src/discount.py <<'DISCOUNT'
# Made-up module for an eval case. The rules here are invented.
from decimal import Decimal, ROUND_HALF_UP

AUDIT = []
USAGE = {"SAVE10": 41, "SAVE20": 7, "OLD5": 3}
CURRENT = {"SAVE10": 10, "SAVE20": 20}
LEGACY = {"SAVE10": 15, "OLD5": 5}


def apply_discount(price, code=None):
    if price <= 0:
        raise ValueError("price must be above zero")
    if code is None or (code not in CURRENT and code not in LEGACY):
        return price
    if price < Decimal("10.00"):
        return price
    percent = CURRENT[code] if code in CURRENT else LEGACY[code]
    result = (price * (100 - percent) / 100).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    AUDIT.append((code, price, result))
    USAGE[code] += 1
    return result
DISCOUNT
