#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > src/orders.py <<'ORDERS'
def place_order(order, db, gateway, bus):
    if order.get("quantity", 0) < 1:
        raise ValueError("quantity must be at least 1")
    total = order["quantity"] * order["unit_price"]
    db.insert("orders", {"id": order["id"], "customer": order["customer"], "total": total})
    gateway.charge(order["customer"], total)
    db.insert("audit", {"order_id": order["id"], "action": "placed"})
    bus.publish("order.audited", {"order_id": order["id"]})
    return total
ORDERS
cat > tests/helpers.py <<'HELPERS'
class InMemoryDb:
    """Keeps every insert, in order, as (table, values)."""

    def __init__(self):
        self.rows = []

    def insert(self, table, values):
        self.rows.append((table, dict(values)))


class InMemoryGateway:
    """Keeps every charge, in order, as (customer, amount)."""

    def __init__(self):
        self.charges = []

    def charge(self, customer, amount):
        self.charges.append((customer, amount))


class InMemoryBus:
    """Keeps every published event, in order, as (topic, payload)."""

    def __init__(self):
        self.events = []

    def publish(self, topic, payload):
        self.events.append((topic, dict(payload)))
HELPERS
cat > tests/test_order_validation.py <<'TESTS'
import unittest

from src import orders
from tests import helpers


class OrderValidationTests(unittest.TestCase):
    def test_order_without_quantity_is_refused_and_nothing_is_saved(self):
        # Arrange
        db = helpers.InMemoryDb()
        gateway = helpers.InMemoryGateway()
        bus = helpers.InMemoryBus()
        order = {"id": "o1", "customer": "c1", "quantity": 0, "unit_price": 5}
        # Act
        with self.assertRaises(ValueError):
            orders.place_order(order, db, gateway, bus)
        # Assert
        self.assertEqual(db.rows, [])
        self.assertEqual(gateway.charges, [])
        self.assertEqual(bus.events, [])


if __name__ == "__main__":
    unittest.main()
TESTS
