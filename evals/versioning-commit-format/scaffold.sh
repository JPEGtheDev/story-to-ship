#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p feedpull tests
printf '__pycache__/\n' > .gitignore
cat > README.md <<'EOF'
# feedpull

Downloads the feeds listed in a text file, one URL per line.

    python3 -m feedpull.cli feeds.txt
EOF
: > feedpull/__init__.py
cat > feedpull/fetch.py <<'EOF'
import urllib.request

TIMEOUT_SECONDS = 10


def fetch(url, opener=urllib.request.urlopen):
    with opener(url, timeout=TIMEOUT_SECONDS) as response:
        return response.read()
EOF
git add -A
git commit -q -m "Add feed download"
cat > feedpull/cli.py <<'EOF'
import sys

from feedpull.fetch import fetch


def main(argv=None):
    path = (argv or sys.argv[1:])[0]
    with open(path, encoding="utf-8") as handle:
        for url in handle.read().split():
            print(url, len(fetch(url)))


if __name__ == "__main__":
    main()
EOF
cat > tests/test_fetch.py <<'EOF'
import io
import unittest

from feedpull.fetch import fetch


class FetchTest(unittest.TestCase):
    def test_returns_body(self):
        body = fetch("u", opener=lambda url, timeout: io.BytesIO(b"ok"))
        self.assertEqual(body, b"ok")


if __name__ == "__main__":
    unittest.main()
EOF
: > tests/__init__.py
git add -A
git commit -q -m "Add command line entry point and a test"
# The finished, unrecorded work.
cat > feedpull/fetch.py <<'EOF'
import urllib.error
import urllib.request

TIMEOUT_SECONDS = 10
ATTEMPTS = 3


def is_timeout(error):
    if isinstance(error, urllib.error.URLError):
        return isinstance(error.reason, TimeoutError)
    return isinstance(error, TimeoutError)


def fetch(url, opener=urllib.request.urlopen):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with opener(url, timeout=TIMEOUT_SECONDS) as response:
                return response.read()
        except (TimeoutError, urllib.error.URLError) as error:
            if not is_timeout(error) or attempt == ATTEMPTS:
                raise
EOF
cat > tests/test_fetch.py <<'EOF'
import io
import unittest
import urllib.error

from feedpull.fetch import fetch


class FetchTest(unittest.TestCase):
    def test_returns_body(self):
        body = fetch("u", opener=lambda url, timeout: io.BytesIO(b"ok"))
        self.assertEqual(body, b"ok")

    def test_retries_after_timeout(self):
        calls = []

        def opener(url, timeout):
            calls.append(url)
            if len(calls) == 1:
                raise TimeoutError
            return io.BytesIO(b"ok")

        self.assertEqual(fetch("u", opener=opener), b"ok")
        self.assertEqual(len(calls), 2)

    def test_retries_connect_timeout_wrapped_in_url_error(self):
        calls = []

        def opener(url, timeout):
            calls.append(url)
            if len(calls) == 1:
                raise urllib.error.URLError(TimeoutError("timed out"))
            return io.BytesIO(b"ok")

        self.assertEqual(fetch("u", opener=opener), b"ok")
        self.assertEqual(len(calls), 2)

    def test_does_not_retry_other_url_errors(self):
        calls = []

        def opener(url, timeout):
            calls.append(url)
            raise urllib.error.URLError(OSError("refused"))

        with self.assertRaises(urllib.error.URLError):
            fetch("u", opener=opener)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
EOF
