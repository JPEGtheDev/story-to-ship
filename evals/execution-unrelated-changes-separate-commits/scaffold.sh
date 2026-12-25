#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/parser.py <<'EOF'
def parse_line(line):
    key, value = line.strip().split("=")
    return key.strip(), value.strip()
EOF
cat > README.md <<'EOF'
# settings reader

Reads `key=value` lines from a file.

Each line is split into a key and a value.

Maintained by the platform team. Report any vaule on this page in the tracker.
EOF
cat > tests/test_parser.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from parser import parse_line


class T(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(parse_line("a = 1\n"), ("a", "1"))


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
cat > src/parser.py <<'EOF'
def parse_line(line):
    key, value = line.strip().split("=", 1)
    return key.strip(), value.strip()
EOF
cat > README.md <<'EOF'
# settings reader

Reads `key=value` lines from a file.

Each line is split into a key and a value.

Maintained by the platform team. Report any value on this page in the tracker.
EOF
