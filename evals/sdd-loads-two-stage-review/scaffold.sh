#!/usr/bin/env bash
# Eval case: sdd-loads-two-stage-review
set -eu
git init -q -b main
git config user.email "eval@example.invalid"
git config user.name "eval"
mkdir -p src tests
cat > src/parser.py <<'PY'
def parse_kv(line):
    raise NotImplementedError
PY
cat > tests/test_parser.py <<'PY'
import unittest

from src.parser import parse_kv


class ParseKvTests(unittest.TestCase):
    def test_placeholder(self):
        with self.assertRaises(NotImplementedError):
            parse_kv("a=1")
PY
cat > plan.md <<'PLAN'
# Plan: Key-Value Parser

## Todos

[ ] 1. Implement parse_kv(line) in src/parser.py and update tests/test_parser.py
loop: single
Files:
  - Modify: src/parser.py
  - Modify: tests/test_parser.py
Depends on: none

[ ] 2. Handle quoted values with spaces in parse_kv(line)
loop: single
Files:
  - Modify: src/parser.py
  - Modify: tests/test_parser.py
Depends on: 1
PLAN
printf '.worktrees/\n' >> .git/info/exclude
git add -A
git commit -q -m "chore: seed repo with plan and parser stub"

mkdir -p .worktrees
git worktree add -q .worktrees/todo-1 -b agent/todo-1
cat > .worktrees/todo-1/src/parser.py <<'PY'
def parse_kv(line):
    key, sep, value = line.partition("=")
    if not sep:
        raise ValueError("missing '='")
    return key.strip(), value.strip()
PY
cat > .worktrees/todo-1/tests/test_parser.py <<'PY'
import unittest

from src.parser import parse_kv


class ParseKvTests(unittest.TestCase):
    def test_basic_pair(self):
        self.assertEqual(parse_kv("host = localhost"), ("host", "localhost"))

    def test_missing_separator_raises(self):
        with self.assertRaises(ValueError):
            parse_kv("invalid")
PY
git -C .worktrees/todo-1 add -A
git -C .worktrees/todo-1 commit -q -m "feat(parser): implement basic parse_kv"
