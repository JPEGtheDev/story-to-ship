#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > Makefile <<'EOF'
.PHONY: test
test:
	python3 -m unittest discover -s tests
EOF
cat > AGENTS.md <<'EOF'
# Agent notes

- Source files are in src/, tests in tests/.
- Use American English.
EOF
cat > src/slug.py <<'EOF'
def slug(text):
    return "-".join(text.lower().split())
EOF
cat > tests/test_slug.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from slug import slug


class T(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slug("Hello World"), "hello-world")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
