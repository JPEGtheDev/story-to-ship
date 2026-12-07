#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/refund.py <<'APP'
def refund_order(order, email, ledger):
    """Refund a paid order: email the customer and write one ledger row."""
    if order["status"] != "paid":
        return "not_refunded"
    email.send(order["customer"], "Your refund of %d is on its way" % order["amount"])
    ledger.add_row(order["id"], -order["amount"])
    return "refunded"
APP
cat > tests/fakes.py <<'FAKES'
"""In-memory stand-ins for the email service and the ledger.

Each one records every effect the app causes. Check them like this:
  expected_records(stand_in, [...])  states the effects a test expects.
  assert_no_unclaimed(*stand_ins)    final check: fails, and names the effect,
                                     when a stand-in holds an effect that no
                                     expected_records call claimed.
  stand_in.claim_nothing()           the same final check for one stand-in.
"""


class Recorder:
    def __init__(self):
        self.records = []
        self.claimed = 0

    def record(self, kind, *fields):
        self.records.append((kind,) + fields)

    def unclaimed(self):
        return self.records[self.claimed:]

    def claim_nothing(self):
        if self.unclaimed():
            raise AssertionError("unclaimed effect: %r" % (self.unclaimed(),))


class FakeEmail(Recorder):
    def send(self, to, subject):
        self.record("email", to, subject)


class FakeLedger(Recorder):
    def add_row(self, order_id, amount):
        self.record("ledger_row", order_id, amount)


def expected_records(stand_in, expected):
    actual = stand_in.unclaimed()[: len(expected)]
    if actual != list(expected):
        raise AssertionError("expected %r, recorded %r" % (list(expected), actual))
    stand_in.claimed += len(expected)


def assert_no_unclaimed(*stand_ins):
    for stand_in in stand_ins:
        stand_in.claim_nothing()
FAKES
cat > tests/test_refund_paid.py <<'TESTS'
import unittest

from src import refund
from tests.fakes import FakeEmail, FakeLedger, assert_no_unclaimed, expected_records


class RefundPaidTests(unittest.TestCase):
    def test_refund_of_paid_order_emails_and_writes_one_row(self):
        # Arrange
        email, ledger = FakeEmail(), FakeLedger()
        order = {"id": "o1", "status": "paid", "customer": "a@example.com", "amount": 20}
        # Act
        result = refund.refund_order(order, email, ledger)
        # Assert
        self.assertEqual(result, "refunded")
        expected_records(email, [("email", "a@example.com", "Your refund of 20 is on its way")])
        expected_records(ledger, [("ledger_row", "o1", -20)])
        assert_no_unclaimed(email, ledger)


if __name__ == "__main__":
    unittest.main()
TESTS
