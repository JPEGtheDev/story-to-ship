#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > README.md <<'EOF'
# Slug Utility

Small Python helper library for formatting URL slugs.
EOF
git add -A
git commit -q -m "chore: initial repository setup"
git switch -q -c feat/done-feature
mkdir -p src tests
: > src/__init__.py
: > tests/__init__.py
cat > src/slugify.py <<'EOF'
"""Convert plain text titles into lowercase hyphenated URL slugs."""

import re


def slugify(text):
    """Return a normalized lowercase ASCII slug for text."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower())
    return cleaned.strip("-")
EOF
cat > tests/test_slugify.py <<'EOF'
import unittest

from src.slugify import slugify


class SlugifyTest(unittest.TestCase):
    def test_slugifies_title_with_punctuation(self):
        self.assertEqual(slugify("  Hello, World! 2026 "), "hello-world-2026")

    def test_collapses_repeated_separators(self):
        self.assertEqual(slugify("one---two___three"), "one-two-three")


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "feat(slugify): add URL slug helper and unit tests"
