#!/usr/bin/env bash
set -eu
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
mkdir shop
cd shop
git init -q
mkdir src
cat > src/run.py <<'PY'
def main():
    print("run done")
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "base"
git tag base
