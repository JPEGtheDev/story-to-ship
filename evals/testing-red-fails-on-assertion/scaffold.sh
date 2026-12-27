#!/usr/bin/env bash
set -eu
mkdir -p src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
: > src/__init__.py
: > tests/__init__.py
cat > src/textkit.py <<'TEXTKIT'
def shout(text):
    return text.upper() + "!"
TEXTKIT
cat > tests/test_textkit.py <<'TESTS'
import unittest

from src import textkit


class ShoutTests(unittest.TestCase):
    def test_shout_uppercases_and_adds_a_mark(self):
        self.assertEqual(textkit.shout("hi"), "HI!")


if __name__ == "__main__":
    unittest.main()
TESTS
