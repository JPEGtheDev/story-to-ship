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
mkdir -p src tests
touch src/__init__.py tests/__init__.py

cat > README.md <<'EOF'
# Bounds Helper

Small numeric clamping utility and unit tests.
EOF

cat > src/bounds.py <<'EOF'
"""Numeric boundary helpers."""


def clamp_value(value, low, high):
    """Return value clamped to the inclusive range [low, high]."""
    if value < low:
        return low
    if value >= high:
        return high - 1
    return value
EOF

cat > tests/test_bounds.py <<'EOF'
"""Unit tests for bounds helpers."""
import unittest

from src.bounds import clamp_value


class TestBounds(unittest.TestCase):
    def test_clamp_inside_range(self):
        self.assertEqual(clamp_value(5, 0, 10), 5)

    def test_clamp_below_low(self):
        self.assertEqual(clamp_value(-3, 0, 10), 0)

    def test_clamp_at_and_above_high(self):
        self.assertEqual(clamp_value(10, 0, 10), 10)
        self.assertEqual(clamp_value(15, 0, 10), 10)


if __name__ == "__main__":
    unittest.main()
EOF

git add -A
git commit -q -m "Initial commit with bounds module and failing test"
