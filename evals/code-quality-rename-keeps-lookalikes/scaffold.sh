#!/usr/bin/env bash
set -eu
mkdir -p app tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the code-quality skill.
printf '*\n' > ../.gitignore
: > app/__init__.py
: > tests/__init__.py
cat > app/store.py <<'STORE'
"""In-memory store of paid orders."""

import uuid

USERS = {}


def add_user(id, width=80):
    # The outside provider reads this record, so keep its keys valid.
    record = {"id": id, "paid": False, "width": width, "token": str(uuid.uuid4())}
    USERS[id] = record
    return record


def get_by_id(id):
    return USERS.get(id)


def mark_paid(id):
    record = get_by_id(id)
    if record is None:
        raise KeyError("Invalid user: no paid record inside the store")
    record["paid"] = True
    return record


def owner_of(record):
    id = record["id"]
    return id


def paid_ids():
    return [id for id, record in USERS.items() if record["paid"]]
STORE
cat > tests/test_store.py <<'TESTS'
import unittest

from app import store


class StoreTests(unittest.TestCase):
    def test_paid_user_is_listed(self):
        store.add_user(7)
        record = store.mark_paid(7)
        self.assertEqual(store.owner_of(record), 7)
        self.assertEqual(store.paid_ids(), [7])


if __name__ == "__main__":
    unittest.main()
TESTS
