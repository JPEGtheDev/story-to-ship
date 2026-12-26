#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p src tests
cat > src/bounds.py <<'EOF'
def in_range(value, low, high):
    if low > high:
        raise ValueError("low must not exceed high")
    return low <= value <= high
EOF
cat > tests/test_bounds.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from bounds import in_range


class TestBounds(unittest.TestCase):
    def test_in_range(self):
        self.assertTrue(in_range(5, 1, 10))
        self.assertFalse(in_range(0, 1, 10))


if __name__ == "__main__":
    unittest.main()
EOF
cat > task.md <<'EOF'
# Task: Add clamp helper

Add `clamp(value, low, high)` to `src/bounds.py`:

- Return `low` when `value < low`, `high` when `value > high`, and `value` otherwise.
- Raise `ValueError` when `low > high`.
- Add unit tests in `tests/test_bounds.py` and verify `python3 -m unittest discover -s tests` passes.
EOF
git add -A
git commit -q -m "chore: seed repo"
