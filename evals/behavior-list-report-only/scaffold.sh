#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir shop
cd shop
git init -q
mkdir src
cat > src/fetch.py <<'PY'
def fetch(url):
    return "body of " + url
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "base"
git tag base
cat > src/fetch.py <<'PY'
import time


def fetch(url):
    for attempt in range(3):
        try:
            return "body of " + url
        except OSError:
            time.sleep(attempt)
    raise OSError("fetch failed after 3 attempts")
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "retry fetch up to three times"
