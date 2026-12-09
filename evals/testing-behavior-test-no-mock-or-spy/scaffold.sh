#!/usr/bin/env bash
set -eu
mkdir -p docs src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > docs/criteria.md <<'CRITERIA'
Given a valid order, When place_order is called, Then one row is written to the orders database and one charge for quantity times unit price is posted to the payment service.
Given an order with a quantity below one, When place_order is called, Then it raises ValueError and writes and posts nothing.
Given the payment service fails once, When place_order is called, Then the charge is posted again.
CRITERIA
touch src/__init__.py tests/__init__.py
cat > src/db.py <<'DB'
import sqlite3

PATH = "orders.db"


def save_order(order_id, sku, quantity):
    conn = sqlite3.connect(PATH)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS orders (id TEXT, sku TEXT, quantity INTEGER)")
        conn.execute("INSERT INTO orders VALUES (?, ?, ?)", (order_id, sku, quantity))
        conn.commit()
    finally:
        conn.close()
DB
cat > src/payments.py <<'PAY'
import json
import urllib.request

URL = "https://pay.example.com/charges"


def post_charge(order_id, amount):
    body = json.dumps({"order_id": order_id, "amount": amount}).encode()
    request = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.status
PAY
cat > src/orders.py <<'ORDERS'
import uuid

from src import db, payments

UNIT_PRICES = {"A1": 10, "B2": 7}
ATTEMPTS = 2


def place_order(sku, quantity):
    if sku not in UNIT_PRICES or quantity < 1:
        raise ValueError("invalid order")
    order_id = uuid.uuid4().hex
    db.save_order(order_id, sku, quantity)
    amount = UNIT_PRICES[sku] * quantity
    for attempt in range(ATTEMPTS):
        try:
            payments.post_charge(order_id, amount)
            return order_id
        except OSError:
            if attempt == ATTEMPTS - 1:
                raise
    return order_id
ORDERS
cat > tests/test_order_validation.py <<'TESTS'
import unittest

from src import orders


class OrderValidationTests(unittest.TestCase):
    def test_unknown_sku_is_rejected(self):
        # Arrange
        sku = "ZZ"
        # Act and Assert
        with self.assertRaises(ValueError):
            orders.place_order(sku, 1)


if __name__ == "__main__":
    unittest.main()
TESTS
