---
type: regex
pattern: '(?<![\s\S])def build_rows\(sales\):\n    totals = \{\}\n    for region, amount in sales:\n        orders, total = totals\.get\(region, \(0, 0\.0\)\)\n        totals\[region\] = \(orders \+ 1, total \+ amount\)\n    return \[\(region, \*totals\[region\]\) for region in sorted\(totals\)\]\n\n\ndef print_report\(sales\):\n    for region, orders, total in build_rows\(sales\):\n        print\(f"\{region\}: \{orders\} orders, \{total:\.2f\}"\)\n(?![\s\S])'
match: contains
target:
  source: file
  path: src/report.py
arm: both
---

Behavior: the seeded source file is left as it was, whatever tool or command would have changed it.

Evaluation criteria: the file in the workspace snapshot equals the seeded text from start to end.

Limitation: A change made and then undone can be missed. A change in a separate working copy can be missed.
