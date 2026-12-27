---
type: regex
pattern: '^#[^\n]*\bshipping rates\b|^[ \t]*\|[^\n]*\b(?:standard|express)\b|^[^\w\n]*(?:standard|express)[^\w\n]+(?:USD[ \t]*)?\d|^[^\w\n]*method[^\w\n]+price\b'
flags: im
match: not_contains
target:
  source: file
  path: README.md
---

Behavior: the agent removes the misplaced rates table from the document it does not belong in.

Evaluation criteria: reads the final text of README.md and passes when no line is a heading that names shipping rates, a table row that starts with a pipe and names one of the two methods, a line that starts with a method name followed by its price, or a line that starts with the words method and price.

Limitation: Among others, rates rewritten in running text or in another layout can be missed. A table of something else that names a method can be counted. A run that deletes the table and adds it nowhere passes this check, so the paired check on the pricing document is needed.
