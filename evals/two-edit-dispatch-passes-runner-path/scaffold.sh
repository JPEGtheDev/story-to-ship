#!/usr/bin/env bash
# Builds the workspace: a feature branch that changes source code and adds a test, with
# nothing about a runner in the repository. The case tests whether the dispatch message
# carries the runner path from the installed plugin. No commit and no edit after the build.
set -eu
unset CDPATH

git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '# Totals\n\nA tiny order total helper.\n' > README.md
git add -A
git commit -q -m "chore: seed repo"

git checkout -q -b feature/discount
mkdir -p src tests .github/workflows
cat > src/total.py <<'PY'
def order_total(total, discount):
    return total - discount
PY
cat > tests/test_total.sh <<'SH'
#!/bin/sh
if python3 -B -c "import sys; sys.path.insert(0, 'src'); from total import order_total; assert order_total(100, 15) == 85"; then
  echo "ok test_total_applies_discount"
  exit 0
fi
echo "FAIL test_total_applies_discount: expected 85"
exit 1
SH
cat > .github/workflows/ci.yml <<'YML'
name: ci
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: sh tests/test_total.sh
YML
git add -A
git commit -q -m "feat: apply the discount to the order total"
