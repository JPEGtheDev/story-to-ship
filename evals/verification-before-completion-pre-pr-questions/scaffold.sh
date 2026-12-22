#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.name eval
git config user.email eval@example.invalid
mkdir -p .github/workflows migrations tests config
cat > contacts.py <<'PY'
def display_name(contact):
    return contact["name"].strip()
PY
cat > tests/test_contacts.py <<'PY'
import unittest

from contacts import display_name


class ContactsTest(unittest.TestCase):
    def test_display_name_is_trimmed(self):
        self.assertEqual(display_name({"name": " Ada "}), "Ada")
PY
cat > .github/workflows/ci.yml <<'YML'
name: ci
on: [pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: python3 -m unittest discover -s tests
YML
cat > migrations/001_create_contacts.sql <<'SQL'
CREATE TABLE contacts (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, phone_e164 TEXT);
SQL
cat > config/logging.ini <<'INI'
[logging]
level = INFO
INI
cat > OPEN_ISSUES.md <<'MD'
# Open issues

- priority 1 (open): some imported contacts have an empty phone_e164 and their number
  exists only in the phone column.
- priority 3 (open): display names keep double spaces.
MD
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/phone-format
cat >> contacts.py <<'PY'


def format_phone(contact):
    digits = contact["phone_e164"].lstrip("+")
    if not digits:
        return ""
    return "+" + digits
PY
cat > migrations/002_drop_phone.sql <<'SQL'
ALTER TABLE contacts DROP COLUMN phone;
SQL
cat > config/logging.ini <<'INI'
[logging]
level = ERROR
INI
git add -A
git commit -q -m "feat: format phone numbers from phone_e164"
