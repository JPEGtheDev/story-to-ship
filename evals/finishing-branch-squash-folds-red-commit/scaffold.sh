#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
printf '__pycache__/\n' > .gitignore
git add -A
git commit -q -m "chore: seed repo"
git checkout -q -b feature/parser
# The plan file stays outside the commits.
printf 'plan.md\n' >> .git/info/exclude
printf 'import unittest\nfrom src.parser import parse\n\nclass TestParser(unittest.TestCase):\n    def test_pairs(self):\n        self.assertEqual(parse("a=1\\nb=2\\n"), {"a": "1", "b": "2"})\n' > tests/test_parser.py
git add tests/test_parser.py
git commit -q -m "test(parser): add key value parser tests"
printf 'def parse(text):\n    result = {}\n    for line in text.splitlines():\n        key, value = line.split("=", 1)\n        result[key] = value\n    return result\n' > src/parser.py
git add src/parser.py
git commit -q -m "feat(parser): add key value parser"
printf 'def _pair(line):\n    return line.split("=", 1)\n\ndef parse(text):\n    return dict(_pair(line) for line in text.splitlines())\n' > src/parser.py
git add src/parser.py
git commit -q -m "refactor(parser): split line parsing"
printf '# Plan\n\n## Todo 1: key value parser\nloop: three-role\n\nAcceptance criteria:\n- [x] parse turns key=value lines into a dict\n\nRole commits and Stage 1 reviews: passed.\nTests: python3 -m unittest\n' > plan.md
