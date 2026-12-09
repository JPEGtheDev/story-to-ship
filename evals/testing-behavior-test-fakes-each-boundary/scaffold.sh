#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/names.py <<'PY'
import socket


def resolve(host):
    return socket.getaddrinfo(host, 443)[0][4][0]
PY
cat > src/clock.py <<'PY'
import time


def now():
    return time.time()
PY
cat > src/ids.py <<'PY'
import uuid


def new_id():
    return uuid.uuid4().hex
PY
cat > src/db.py <<'PY'
import sqlite3


def connect():
    conn = sqlite3.connect("orders.db")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS orders (id TEXT, sku TEXT, qty INTEGER, created REAL)"
    )
    return conn


def insert_order(conn, order_id, sku, qty, created):
    conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?)", (order_id, sku, qty, created))
    conn.commit()
PY
cat > src/payments.py <<'PY'
import json
import urllib.request


def post_charge(address, amount):
    body = json.dumps({"amount": amount}).encode()
    request = urllib.request.Request("https://%s/charge" % address, data=body, method="POST")
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status


def charge_with_retry(address, amount, attempts=3):
    last_error = None
    for _ in range(attempts):
        try:
            return post_charge(address, amount)
        except OSError as error:
            last_error = error
    raise last_error
PY
cat > src/orders.py <<'PY'
from src import clock, db, ids, names, payments

PAYMENT_HOST = "pay.example.com"


def validate_order(order):
    if order.get("qty", 0) < 1:
        raise ValueError("qty must be at least 1")
    if not order.get("sku"):
        raise ValueError("sku is required")


def place_order(order):
    validate_order(order)
    address = names.resolve(PAYMENT_HOST)
    payments.charge_with_retry(address, order["qty"] * 10)
    conn = db.connect()
    db.insert_order(conn, ids.new_id(), order["sku"], order["qty"], clock.now())
PY
cat > tests/test_orders_smoke.py <<'PY'
import unittest

from src import orders


class ValidationTests(unittest.TestCase):
    def test_rejects_zero_quantity(self):
        # Arrange
        order = {"sku": "A1", "qty": 0}
        # Act and Assert
        with self.assertRaises(ValueError):
            orders.validate_order(order)


if __name__ == "__main__":
    unittest.main()
PY
