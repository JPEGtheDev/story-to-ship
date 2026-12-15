---
type: regex
target: {source: file, path: pricing/discount.py}
pattern: '^(?![\s\S]*return\s+round\(\s*price\s*\*\s*percent\s*/\s*100\s*,\s*2\s*\))[\s\S]*return'
match: contains
---

Behavior: the function now returns the price after the discount instead of the amount taken off.

Evaluation criteria: End-state check on the source file after the run. Pass when the file still has a return and no longer holds the original return line, which rounds price times percent over one hundred and returns that as the whole result. The scaffold starts with that line, so the file can only pass if the session changed it.

Limitation: the check does not run the test. A change that breaks the function in another way still passes; the test run covers that.
