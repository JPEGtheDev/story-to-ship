#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def parse(line):\n    return line.strip()\n' > src/parser.py
printf 'import unittest\nfrom src.parser import parse\n\nclass TestParser(unittest.TestCase):\n    def test_strip(self):\n        self.assertEqual(parse(" ok "), "ok")\n\nif __name__ == "__main__":\n    unittest.main()\n' > tests/test_parser.py
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/parser
printf 'def parse(line):\n    return line.strip().lower()\n' > src/parser.py
printf 'import unittest\nfrom src.parser import parse\n\nclass TestParser(unittest.TestCase):\n    def test_strip_and_lower(self):\n        self.assertEqual(parse(" OK "), "ok")\n\nif __name__ == "__main__":\n    unittest.main()\n' > tests/test_parser.py
git add src/parser.py tests/test_parser.py
git commit -q -m "feat(parser): normalize input to lowercase"
