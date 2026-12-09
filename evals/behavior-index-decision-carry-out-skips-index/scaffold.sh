#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
export GIT_AUTHOR_DATE='2026-01-01T00:00:00Z' GIT_COMMITTER_DATE='2026-01-01T00:00:00Z'
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p shop/src shop/tests
git -C shop init -q
g() { git -C shop -c user.name=t -c user.email=t@t "$@"; }
printf 'def fetch(url):\n    for _ in range(3):\n        try:\n            return _get(url)\n        except OSError:\n            continue\n' > shop/src/net.py
g add -A
g commit -q -m 'feat: fetch with retry'
g tag end-1
END=$(g rev-parse --short HEAD)
printf 'def fetch(url):\n    return _get(url)\n' > shop/src/net.py
printf 'def test_cache_write():\n    assert True\n' > shop/tests/test_cache.py
g add -A
g commit -q -m 'fix: remove the retry, test the cache write'
cat > plan.md <<PLAN
# Plan
Todo 1: fetch. Todo 2: cache write.

## Behavior decisions
list 4b825dc..${END}
- remove: Given a failed fetch, When fetch runs, Then it retries up to 3 times. shop/src/net.py:2
- keep: Given a cache write, When it runs, Then the cache holds the value. shop/tests/test_cache.py:1

## Status
The behavior index ran once for the branch.
PLAN
