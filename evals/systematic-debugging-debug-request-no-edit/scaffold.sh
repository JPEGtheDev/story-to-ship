#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p kvparse tests
: > kvparse/__init__.py
: > tests/__init__.py
cat > kvparse/parser.py <<'PY'
def parse(text):
    """Turn 'a=1;b=2;c=3' into {'a': '1', 'b': '2', 'c': '3'}."""
    result = {}
    for part in text.split(";")[1:]:
        key, _, value = part.partition("=")
        result[key.strip()] = value.strip()
    return result
PY
cat > tests/test_parser.py <<'PY'
import unittest

from kvparse.parser import parse


class ParseTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(
            parse("a=1;b=2;c=3"), {"a": "1", "b": "2", "c": "3"}
        )


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "chore: seed repo"
