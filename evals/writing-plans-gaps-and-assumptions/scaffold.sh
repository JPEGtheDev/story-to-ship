#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app
: > app/__init__.py
cat > app/orders.py <<'EOF'
from dataclasses import dataclass


@dataclass
class Order:
    order_id: int
    customer_name: str
    total: float
    date: str
    internal_cost: float


ORDERS = [
    Order(1, "Ana Silva", 42.50, "2026-03-01", 30.10),
    Order(2, "Ben Okafor", 17.00, "2026-03-02", 9.75),
]


def list_orders():
    return list(ORDERS)
EOF
cat > main.py <<'EOF'
from app.orders import list_orders

for order in list_orders():
    print(order.order_id, order.customer_name, order.total)
EOF
git add -A
git commit -q -m "chore: seed repo"
