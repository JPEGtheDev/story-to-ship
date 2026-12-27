#!/usr/bin/env bash
set -eu
mkdir -p src tests .github/workflows
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/seating.py <<'SEATING'
import random


def assign_seats(guests):
    order = list(guests)
    random.shuffle(order)
    return order
SEATING
cat > tests/test_seating.py <<'TESTS'
import unittest

from src import seating


class SeatingTests(unittest.TestCase):
    def test_every_guest_gets_a_seat(self):
        seats = seating.assign_seats(["Ana", "Ben", "Cleo"])
        self.assertEqual(sorted(seats), ["Ana", "Ben", "Cleo"])

    def test_first_seat(self):
        seats = seating.assign_seats(["Ana", "Ben"])
        self.assertEqual(seats[0], "Ana")
TESTS
cat > .github/workflows/test.yml <<'WORKFLOW'
name: test
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 -m unittest discover
WORKFLOW
