#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs src tests
touch src/__init__.py tests/__init__.py
cat > README.md <<'EOF'
# String Utils

Small utilities for normalizing and checking text.
EOF
cat > docs/plan.md <<'EOF'
# Implementation Plan

1. Todo 1: Add `normalize_whitespace(text)` to `src/text_utils.py` and add unit tests in `tests/test_text_utils.py`.
2. Todo 2: Add `truncate(text, max_len)` to `src/text_utils.py` and add unit tests in `tests/test_text_utils.py`.
EOF
cat > src/text_utils.py <<'EOF'
"""Text helper functions."""


def is_blank(text):
    """Return True when text is empty or whitespace-only."""
    return len(text.strip()) == 0
EOF
cat > tests/test_text_utils.py <<'EOF'
"""Unit tests for text_utils."""
import unittest
from src.text_utils import is_blank


class TestTextUtils(unittest.TestCase):
    def test_is_blank(self):
        self.assertTrue(is_blank("  "))
        self.assertFalse(is_blank("hi"))


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/text-helpers
