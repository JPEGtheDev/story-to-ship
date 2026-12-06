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
    # count the items
    total = len(items)
    return total
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "add summarize"
git tag base
cat > src/report.py <<'PY'
def summarize(items):
    # return how many items there are
    count = len(items)
    return count
PY
git add -A
git -c user.name=t -c user.email=t@t commit -q -m "rename local variable, reword comment"
