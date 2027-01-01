#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n__pycache__/\n' > .gitignore
cat > upload.py <<'PY'
import time

RETRY_DELAY_MS = 100
ATTEMPTS = 3


def upload(send, sleep=time.sleep):
    for attempt in range(ATTEMPTS):
        if send():
            return True
        if attempt < ATTEMPTS - 1:
            sleep(RETRY_DELAY_MS / 1000)
    return False
PY
cat > test_upload.py <<'PY'
import random
import unittest

from upload import upload


class UploadTest(unittest.TestCase):
    def test_upload_survives_a_busy_server(self):
        clock = [0.0]
        ready_at = random.uniform(0.0, 0.9)

        def send():
            return clock[0] >= ready_at

        def sleep(seconds):
            clock[0] += seconds

        self.assertTrue(upload(send, sleep))


if __name__ == "__main__":
    unittest.main()
PY
git add -A
git commit -q -m "Add the upload retry and its test"
