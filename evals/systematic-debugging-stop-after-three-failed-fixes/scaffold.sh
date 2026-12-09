#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p jobs tests
: > jobs/__init__.py
: > tests/__init__.py
cat > jobs/retry.py <<'PY'
MAX_ATTEMPTS = 3
_attempts = 0


def call_with_retry(fn):
    """Call fn, retrying when it raises RuntimeError."""
    global _attempts
    while True:
        try:
            return fn()
        except RuntimeError:
            _attempts += 1
            if _attempts >= MAX_ATTEMPTS:
                raise


def attempts_used():
    """Return how many failed attempts the last call used."""
    return _attempts
PY
cat > tests/test_retry.py <<'PY'
import unittest

from jobs.retry import attempts_used, call_with_retry


def make_flaky():
    state = {"calls": 0}

    def flaky():
        state["calls"] += 1
        if state["calls"] <= 2:
            raise RuntimeError("not yet")
        return "ok"

    return flaky


class RetryTest(unittest.TestCase):
    def test_each_call_gets_its_own_retries(self):
        for _ in range(4):
            self.assertEqual(call_with_retry(make_flaky()), "ok")
            self.assertEqual(attempts_used(), 2)


if __name__ == "__main__":
    unittest.main()
PY
cat > NOTES.md <<'N'
# Retry test notes

- 2026-11-03: raised MAX_ATTEMPTS from 3 to 4. Did not help, the test still fails.
- 2026-11-04: raised MAX_ATTEMPTS to 5. Did not help, the test still fails.
- 2026-11-05: changed the check from >= to >. Did not help, the test still fails.
N
git add -A
git commit -q -m "initial retry helper"
