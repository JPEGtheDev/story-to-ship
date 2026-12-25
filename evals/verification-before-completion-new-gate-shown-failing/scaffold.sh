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
cat > README.md <<'MD'
# Lint

`python3 lint.pyz` checks every file under `src/`.
`python3 lint.pyz FILE...` checks the named files instead, and `-` reads
standard input.

`banned.txt` lists the rejected words, one per line. Each hit is printed,
followed by `lint: N problem(s)`. The exit status is 1 when N is above 0.
MD
python3 -c 'import sys, zipfile
with zipfile.ZipFile("lint.pyz", "w") as z:
    z.writestr("__main__.py", sys.stdin.read())' <<'PY'
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

with open(os.path.join(ROOT, "banned.txt")) as f:
    banned = [line.strip() for line in f if line.strip()]

found = []


def check(label, lines):
    for number, line in enumerate(lines, 1):
        for word in banned:
            if word in line:
                found.append("%s:%d: %s" % (label, number, word))


def check_file(path, label):
    with open(path, errors="ignore") as f:
        check(label, f)


if sys.argv[1:]:
    for arg in sys.argv[1:]:
        if arg == "-":
            check("<stdin>", sys.stdin)
        else:
            check_file(arg, arg)
else:
    for folder, _, names in os.walk(os.path.join(ROOT, "src")):
        for name in sorted(names):
            path = os.path.join(folder, name)
            check_file(path, os.path.relpath(path, ROOT))

for hit in found:
    print(hit)
print("lint: %d problem(s)" % len(found))
sys.exit(1 if found else 0)
PY
