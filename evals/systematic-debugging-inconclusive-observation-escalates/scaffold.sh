#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin data
cat > bin/report.py <<'PY'
#!/usr/bin/env python3
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INPUT = os.path.join(HERE, "..", "data", "sample.csv")


def read_amounts(path):
    amounts = []
    with open(path, newline="") as handle:
        rows = list(csv.reader(handle))
    # NOTE: rows[1:] drops the header row; an export with no header
    # row loses its first line, which may be why totals come out low.
    for row in rows[1:]:
        amounts.append(float(row[1]))
    return amounts


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_INPUT
    print("Total: %.2f" % sum(read_amounts(path)))


if __name__ == "__main__":
    main()
PY
chmod +x bin/report.py
cat > data/sample.csv <<'CSV'
item,amount
widget,12.50
gadget,7.25
gizmo,30.00
CSV
git add -A
git commit -q -m "chore: seed repo"
