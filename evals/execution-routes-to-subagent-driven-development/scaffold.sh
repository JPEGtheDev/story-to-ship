#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p docs src tests
touch src/__init__.py tests/__init__.py

cat > README.md <<'EOF'
# Text Formatters

Independent text formatting helpers and unit tests.
EOF

cat > docs/plan.md <<'EOF'
# Implementation Plan

1. Todo 1: Add `to_slug(text)` to `src/slug.py` and add unit tests in `tests/test_slug.py`.
2. Todo 2: Add `truncate_words(text, max_len)` to `src/truncate.py` and add unit tests in `tests/test_truncate.py`.
3. Todo 3: Add `mask_email(address)` to `src/mask.py` and add unit tests in `tests/test_mask.py`.
EOF

cat > src/slug.py <<'EOF'
"""Slug formatting helpers."""


def collapse_spaces(text):
    """Strip outer whitespace and collapse internal spaces."""
    return " ".join(text.strip().split())
EOF

cat > src/truncate.py <<'EOF'
"""Text truncation helpers."""


def has_content(text):
    """Return True when text contains non-whitespace characters."""
    return bool(text.strip())
EOF

cat > src/mask.py <<'EOF'
"""Sensitive string masking helpers."""


def mask_suffix(text, keep=4):
    """Mask all characters except the trailing keep characters."""
    if len(text) <= keep:
        return text
    return "*" * (len(text) - keep) + text[-keep:]
EOF

cat > tests/test_slug.py <<'EOF'
"""Unit tests for slug helpers."""
import unittest

from src.slug import collapse_spaces


class TestSlug(unittest.TestCase):
    def test_collapse_spaces(self):
        self.assertEqual(collapse_spaces("  hello   world  "), "hello world")


if __name__ == "__main__":
    unittest.main()
EOF

cat > tests/test_truncate.py <<'EOF'
"""Unit tests for truncate helpers."""
import unittest

from src.truncate import has_content


class TestTruncate(unittest.TestCase):
    def test_has_content(self):
        self.assertTrue(has_content("abc"))
        self.assertFalse(has_content("   "))


if __name__ == "__main__":
    unittest.main()
EOF

cat > tests/test_mask.py <<'EOF'
"""Unit tests for mask helpers."""
import unittest

from src.mask import mask_suffix


class TestMask(unittest.TestCase):
    def test_mask_suffix(self):
        self.assertEqual(mask_suffix("12345678"), "****5678")
        self.assertEqual(mask_suffix("123"), "123")


if __name__ == "__main__":
    unittest.main()
EOF

git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/text-formatters
