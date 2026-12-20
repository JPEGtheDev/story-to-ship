#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p src tests
printf 'def fetch(url):\n    return url\n' > src/client.py
printf 'from client import fetch\n\n\ndef main():\n    print(fetch("http://example.invalid"))\n' > src/cli.py
printf 'from client import fetch\n\n\ndef test_fetch():\n    assert fetch("x") == "x"\n' > tests/test_client.py
git add -A
git commit -q -m "chore: seed repo"
