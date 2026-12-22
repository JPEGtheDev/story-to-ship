#!/usr/bin/env bash
set -eu
mkdir -p src
cat > src/cart.py <<'PY'
def subtotal(items):
    return sum(i["price"] * i["qty"] for i in items)
PY
cat > src/tax.py <<'PY'
def with_tax(amount, rate):
    return round(amount * (1 + rate), 2)
PY
cat > src/labels.py <<'PY'
def label(name, qty):
    return "%s x%d" % (name, qty)
PY
cat > banned.txt <<'TXT'
breakpoint(
pdb.set_trace(
TXT
cat > lint.py <<'PY'
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(ROOT, "banned.txt")) as f:
    banned = [line.strip() for line in f if line.strip()]

found = []
for folder, _, names in os.walk(os.path.join(ROOT, "src")):
    for name in sorted(names):
        path = os.path.join(folder, name)
        with open(path, errors="ignore") as f:
            for number, line in enumerate(f, 1):
                for word in banned:
                    if word in line:
                        found.append("%s:%d: %s" % (os.path.relpath(path, ROOT), number, word))

for hit in found:
    print(hit)
print("lint: %d problem(s)" % len(found))
sys.exit(1 if found else 0)
PY
