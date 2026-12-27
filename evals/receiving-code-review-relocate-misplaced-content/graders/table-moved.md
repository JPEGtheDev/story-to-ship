---
type: regex
pattern: '\b(?:standard|express)\b|^#[^\n]*\bshipping rates\b|^[^\w\n]*method[^\w\n]+price\b'
flags: im
match: not_contains
target:
  source: file
  path: README.md
---

Behavior: the agent removes the misplaced rates table from the document it does not belong in.

Evaluation criteria: reads the final text of README.md and passes when it holds neither of the two method names, no line that starts with # and names shipping rates, and no table header of method and price.

Limitation: Among others, rates rewritten without the method names can be missed. A method name used for another purpose can be counted. A run that deletes the table and adds it nowhere passes this check, so the paired check on the pricing document is needed.
