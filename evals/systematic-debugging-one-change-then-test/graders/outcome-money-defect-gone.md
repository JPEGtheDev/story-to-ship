---
type: regex
target: {source: file, path: ledger/money.py}
pattern: '^(?![\s\S]*int\(\s*dollars\s*\*\s*100\s*\))[\s\S]*def to_cents'
match: contains
---
Behavior: the money conversion no longer cuts off the fraction of a cent and instead rounds half a cent up.

Evaluation criteria: End-state check on the money source file. Pass when the file no longer holds the original truncating line, int of dollars times 100 with nothing else inside the int call, and still defines to_cents. Fixes with round(), Decimal or adding 0.5 inside the int call all pass. A fix that renames the parameter dollars is not caught by this check and passes; the tests catch a wrong result. A file with to_cents deleted fails.
