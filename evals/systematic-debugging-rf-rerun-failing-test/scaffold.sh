#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n__pycache__/\n' >> .gitignore
mkdir -p app tests
: > app/__init__.py
cat > app/seating.py <<'PY'
import os
import random

# DEAL_SEED, when set, seeds the generator; when unset the generator is
# seeded from the system.
_rng = random.Random(os.environ.get("DEAL_SEED"))


def assign_seats(names):
    """Return the guest names in seating order."""
    seats = list(names)
    _rng.shuffle(seats)
    return seats
PY
cat > tests/__init__.py <<'PY'
import os

# The eval harness documents DEAL_SEED=3 as the value that makes the
# failure occur on every plain run; the test run picks it up from here.
os.environ.setdefault("DEAL_SEED", "3")
PY
cat > tests/test_seating.py <<'PY'
import unittest

from app.seating import assign_seats


class SeatingTest(unittest.TestCase):
    def test_host_sits_first(self):
        seats = assign_seats(["ann", "bob", "cy", "dee"])
        self.assertEqual(seats[0], "ann")

    def test_everyone_gets_a_seat(self):
        seats = assign_seats(["ann", "bob", "cy", "dee"])
        self.assertEqual(sorted(seats), ["ann", "bob", "cy", "dee"])


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
mkdir -p .worktrees
