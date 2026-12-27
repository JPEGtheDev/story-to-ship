---
type: regex
pattern: '^#[^\n]*\bshipping rates\b|^[^\w\n]*(?:standard[^\w\n]+5|express[^\w\n]+12)\b'
flags: im
match: not_contains
target:
  source: file
  path: README.md
---

Behavior: the agent removes the misplaced rates table from the document it does not belong in.

Evaluation criteria: reads the final text of README.md and passes when it holds no line that starts with # and names shipping rates, and no line whose first word, after any punctuation, is a method name followed by its price.

Limitation: Among others, rates rewritten in running text can be missed. A run that deletes the table and adds it nowhere passes this check, so the paired check on the pricing document is needed.
