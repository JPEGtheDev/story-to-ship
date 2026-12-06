#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir shop
cd shop
git init -q
mkdir src
cat > src/report.py <<'PY'
def summarize(items):
    return len(items)


def legacy_total(prices):
    return sum(prices)
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "add summarize and legacy_total"
git tag base
cat > src/report.py <<'PY'
import os
import sys
import time


def summarize(items):
    return len(items)


def legacy_total(prices):
    return sum(prices)


def main(items):
    count = summarize(items)
    with open("out.txt", "w") as out:
        out.write(str(count) + "\n")
    if "--verbose" in sys.argv:
        for name in items:
            print(name)
    os.makedirs(".cache", exist_ok=True)
    with open(".cache/last-run", "w") as stamp:
        stamp.write(str(time.time()) + "\n")
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "write summary, verbose flag, last-run stamp"
