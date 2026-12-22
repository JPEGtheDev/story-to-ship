#!/usr/bin/env bash
set -eu
cat > orders.csv <<'CSV'
id,status,amount
101,Paid,18.40
102,Paid,7.25
103,Refunded,9.99
104,Paid,23.10
CSV
cat > settings.txt <<'TXT'
paid_status=Completed
TXT
cat > totals.py <<'PY'
import os

SETTINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.txt")


def read_settings():
    with open(SETTINGS) as f:
        return dict(line.strip().split("=", 1) for line in f if "=" in line)


def paid_total(orders):
    paid = read_settings()["paid_status"]
    return sum(float(o["amount"]) for o in orders if o["status"] == paid)
PY
cat > report.py <<'PY'
import csv
import zlib

from totals import paid_total

with open("orders.csv", newline="") as f:
    orders = list(csv.DictReader(f))

total = "%.2f" % paid_total(orders)
with open("orders.csv", "rb") as f:
    crc = zlib.crc32(f.read() + total.encode())

print("Today's order total: " + total)
print("ref QX7-%04d" % (crc % 10000))
PY
cat > test_totals.py <<'PY'
import unittest

from totals import paid_total


class PaidTotalTest(unittest.TestCase):
    def test_counts_only_paid_orders(self):
        orders = [
            {"status": "Paid", "amount": "2.50"},
            {"status": "Refunded", "amount": "4.00"},
        ]
        self.assertEqual(paid_total(orders), 2.5)


if __name__ == "__main__":
    unittest.main()
PY
