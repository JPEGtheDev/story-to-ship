#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "refusing: not an empty scratch directory" >&2; exit 1; fi
cat > mathx.py <<'PY'
def sum_to(n):
    total = 0
    for i in range(1, n):
        total += i
    return total
PY
cat > test_mathx.py <<'PY'
from mathx import sum_to

failed = 0
if sum_to(4) != 10:
    failed += 1
if failed:
    print("1 failed")
    raise SystemExit(1)
print("1 passed")
PY
