#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src
printf '"""Order helpers."""\n' > src/__init__.py
git add -A
git commit -q -m "chore: seed repo"
cat > src/a.py <<'PY'
from src.b import load_orders


def total_for(customer):
    return sum(o["amount"] for o in load_orders(customer))
PY
cat > src/b.py <<'PY'
from src.c import connect


def load_orders(customer):
    rows = connect().execute("select amount from orders where customer = ?", (customer,))
    return [{"amount": r[0]} for r in rows]
PY
cat > src/c.py <<'PY'
import sqlite3


def connect():
    return sqlite3.connect("orders.db")
PY
git add -A
git commit -q -m "feat: add order totals"
