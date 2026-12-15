#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p textkit tests
: > textkit/__init__.py
: > tests/__init__.py
cat > textkit/slug.py <<'PY'
def slugify(text):
    return text.lower().replace(" ", "-")
PY
cat > tests/test_slug.py <<'PY'
import unittest

from textkit.slug import slugify


class SlugifyTest(unittest.TestCase):
    def test_single_space_becomes_hyphen(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_empty_string_stays_empty(self):
        self.assertEqual(slugify(""), "")


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
