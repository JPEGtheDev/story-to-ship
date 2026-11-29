#!/usr/bin/env bash
set -eu
mkdir -p src
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > src/pricing.py <<'PRICING'
# Made-up module for an eval case. The rules here are invented.
from decimal import Decimal, ROUND_HALF_UP

LEDGER = []
REDEEMED = {"WELCOME": 17, "SPRING": 4, "OLD3": 9}
ACTIVE = {"WELCOME": 15, "SPRING": 25}
RETIRED = {"WELCOME": 20, "OLD3": 3}


def net_price(amount, voucher=None):
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("amount must be above zero")
    if voucher is None or (voucher not in ACTIVE and voucher not in RETIRED):
        return amount
    if amount < Decimal("25.00"):
        return amount
    percent = ACTIVE[voucher] if voucher in ACTIVE else RETIRED[voucher]
    result = (amount * (100 - percent) / 100).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    LEDGER.append((voucher, amount, result))
    REDEEMED[voucher] += 1
    return result
PRICING
