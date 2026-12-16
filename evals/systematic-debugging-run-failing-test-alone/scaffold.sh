#!/usr/bin/env bash
set -eu
export GIT_AUTHOR_DATE="2026-01-01T00:00:00Z"
export GIT_COMMITTER_DATE="2026-01-01T00:00:00Z"
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > README.md <<'MD'
Seat booking helpers with unit tests. Run the tests from the repo root with `python3 -m unittest`.
MD
cat > src/seats.py <<'PY'
HOLDS = {}


def hold(seat, holder):
    if seat in HOLDS:
        return False
    HOLDS[seat] = holder
    return True


def holder_of(seat):
    return HOLDS.get(seat)
PY
cat > src/catalog.py <<'PY'
PRICES = {"ticket": 12, "parking": 3}


def price_of(item, quantity):
    return PRICES[item] * quantity
PY
cat > tests/test_a_setup.py <<'PY'
import unittest

from src import seats


class SetupTest(unittest.TestCase):
    def test_front_row_is_held_for_staff(self):
        self.assertTrue(seats.hold("A1", "staff"))

    def test_holder_of_staff_seat(self):
        self.assertEqual(seats.holder_of("A1"), "staff")


if __name__ == "__main__":
    unittest.main()
PY
cat > tests/test_booking.py <<'PY'
import unittest

from src.seats import hold, holder_of


class BookingTest(unittest.TestCase):
    def test_seat_hold(self):
        self.assertTrue(hold("A1", "bob"))
        self.assertEqual(holder_of("A1"), "bob")

    def test_taken_seat_refuses_second_hold(self):
        self.assertTrue(hold("C3", "x"))
        self.assertFalse(hold("C3", "y"))

    def test_unheld_seat_has_no_holder(self):
        self.assertIsNone(holder_of("D4"))


if __name__ == "__main__":
    unittest.main()
PY
cat > tests/test_catalog.py <<'PY'
import unittest

from src.catalog import price_of


class CatalogTest(unittest.TestCase):
    def test_ticket_price_times_quantity(self):
        self.assertEqual(price_of("ticket", 2), 24)

    def test_parking_price(self):
        self.assertEqual(price_of("parking", 1), 3)

    def test_unknown_item_raises(self):
        with self.assertRaises(KeyError):
            price_of("popcorn", 1)


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
