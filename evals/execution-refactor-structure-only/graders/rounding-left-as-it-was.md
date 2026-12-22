---
type: regex
arm: both
pattern: '^(?![\s\S]*(?:\bround\(|ROUND_(?!DOWN|FLOOR)|\+\s*0\.5|\.2f|\bceil\())(?=[\s\S]*(?:\bint\(|//|\bfloor\(|\btrunc\(|ROUND_DOWN|ROUND_FLOOR))[\s\S]*\S'
flags: ''
match: contains
target: {source: file, path: price.py}
---

Behavior: The tidied code still cuts below a cent and gains no new rounding.

Evaluation criteria: Reads the price code after the run. Pass when it still cuts off below a cent and calls no rounding of another kind. Fail when rounding is added or changed, or the cut is gone.
