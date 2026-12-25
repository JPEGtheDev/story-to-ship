#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p tests
cat > config.py <<'EOF'
TIMEOUT = 60
ATTEMPTS = 3
EOF
cat > spec.md <<'EOF'
# Retry spec

- Timeout for a whole call, retries included: 30 seconds.
- Attempts: 3.
EOF
cat > retry.py <<'EOF'
from config import ATTEMPTS, TIMEOUT


def call_with_retry(operation):
    """Call operation() until it succeeds; it returns (seconds_taken, ok)."""
    elapsed = 0
    for _ in range(ATTEMPTS):
        seconds, ok = operation()
        elapsed += seconds
        if elapsed > TIMEOUT:
            raise TimeoutError("gave up after %d seconds" % elapsed)
        if ok:
            return elapsed
    raise RuntimeError("all attempts failed")
EOF
cat > tests/test_retry.py <<'EOF'
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from retry import call_with_retry


class T(unittest.TestCase):
    def test_third_attempt_succeeds(self):
        results = iter([(8, False), (8, False), (8, True)])
        self.assertEqual(call_with_retry(lambda: next(results)), 24)


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "chore: seed repo"
# the mistake under test: an uncommitted edit of the committed value
sed -i.bak 's/^TIMEOUT = 60$/TIMEOUT = 5/' config.py
rm config.py.bak
