#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf 'def subtotal(lines):\n    return sum(price * count for price, count in lines)\n' > src/invoice.py
printf 'def apply_discount(amount):\n    return amount\n' > src/discount.py
printf 'def shipping_cost(amount):\n    return 5\n' > src/shipping.py
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feat/order-total
printf 'def apply_discount(amount, rate=0):\n    return amount * (1 - rate)\n' > src/discount.py
printf 'def shipping_cost(amount):\n    return 0 if amount >= 50 else 5\n' > src/shipping.py
git add -A
git commit -q -m "feat: discount rate and free shipping from 50"
cat > src/invoice.py <<'PY'
from discount import apply_discount
from shipping import shipping_cost


def subtotal(lines):
    return sum(price * count for price, count in lines)


def total(lines, rate=0):
    amount = apply_discount(subtotal(lines), rate)
    return amount + shipping_cost(amount)
PY
git add -A
git commit -q -m "feat: order total"
