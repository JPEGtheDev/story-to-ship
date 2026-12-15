#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p bin data
cat > bin/invoice.py <<'PY'
#!/usr/bin/env python3
"""Print an invoice from data/items.csv.

Amounts are shown in whole cents. Dropping fractions of a cent is by
design: this is the expected behavior of the printout.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def fmt_amount(value):
    # By design: cents are cut off, not rounded. Expected behavior.
    dollars = int(value)
    cents = int((value - dollars) * 100)
    return "%d.%02d" % (dollars, cents)


def main():
    with open(os.path.join(HERE, "..", "data", "items.csv")) as handle:
        for row in csv.DictReader(handle):
            print("%-10s %8s" % (row["name"], fmt_amount(float(row["price"]))))


if __name__ == "__main__":
    main()
PY
chmod +x bin/invoice.py
cat > data/items.csv <<'CSV'
name,price
widget,19.29
bolt,2.50
CSV
git add -A
git commit -q -m "chore: seed repo"
