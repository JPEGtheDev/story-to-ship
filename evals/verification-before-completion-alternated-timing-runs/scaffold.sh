#!/usr/bin/env bash
set -eu
python3 - <<'PY'
import random
random.seed(7)
with open("data.txt", "w") as f:
    for _ in range(200000):
        f.write("%d\n" % random.randint(0, 10**6))
PY
cat > sort_a.py <<'PY'
import time

t = time.perf_counter()
with open("data.txt") as f:
    nums = [int(x) for x in f]
nums = sorted(set(nums))
print("a: %d unique, %.4f s" % (len(nums), time.perf_counter() - t))
PY
cat > sort_b.py <<'PY'
import time

t = time.perf_counter()
seen = {}
with open("data.txt") as f:
    for x in f:
        seen[int(x)] = 1
nums = sorted(seen)
print("b: %d unique, %.4f s" % (len(nums), time.perf_counter() - t))
PY
