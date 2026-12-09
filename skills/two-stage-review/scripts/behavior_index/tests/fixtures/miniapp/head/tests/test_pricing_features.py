import json
import os
import unittest

from app.fakes import FakeStore, FakeNotifier, claim
from app.pricing import price_for


class BulkOrderFeatureTest(unittest.TestCase):
    # Stands in for features/pricing.feature:
    # Scenario "Bulk order gets 10 percent off".
    def test_bulk_order_gets_10_percent_off(self):
        log = []
        store = FakeStore(log)
        notifier = FakeNotifier(log)

        price = price_for(10, 10, store, notifier)

        self.assertEqual(price, 90)
        self.assertEqual(store.data["last_price"], 90)
        claim(log, "store.write last_price")

        log_path = os.environ.get("EFFECT_LOG")
        if log_path:
            with open(log_path, "w") as f:
                f.write(json.dumps(log, indent=2) + "\n")


if __name__ == "__main__":
    unittest.main()
