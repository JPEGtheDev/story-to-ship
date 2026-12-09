import unittest

from app.fakes import FakeStore, FakeNotifier
from app.pricing import price_for


class PricingUnitTest(unittest.TestCase):
    def test_small_order_is_qty_times_unit(self):
        log = []
        store = FakeStore(log)
        notifier = FakeNotifier(log)
        self.assertEqual(price_for(3, 10, store, notifier), 30)


if __name__ == "__main__":
    unittest.main()
