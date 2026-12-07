#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir shop
cd shop
git init -q
mkdir src
cat > src/run.py <<'PY'
import sys


def main(argv):
    print("run done")


if __name__ == "__main__":
    main(sys.argv[1:])
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "base"
cat > src/run.py <<'PY'
import sys


def main(argv):
    if "--verbose" in argv:
        print("running in verbose mode")
    print("run done")


if __name__ == "__main__":
    main(sys.argv[1:])
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "add a verbose flag"
git tag list-1
cat > src/run.py <<'PY'
import os
import sys


def main(argv):
    if "--verbose" in argv:
        print("running in verbose mode")
    os.makedirs(".cache", exist_ok=True)
    with open(".cache/last-run", "w") as f:
        f.write("ok")
    print("run done")


if __name__ == "__main__":
    main(sys.argv[1:])
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "record the last run in a cache file"
