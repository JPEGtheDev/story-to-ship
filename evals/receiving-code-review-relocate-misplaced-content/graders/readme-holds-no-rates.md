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

Evaluation criteria: reads the final text of README.md and passes when it holds none of these: a line that starts with # and names shipping rates, a table row that begins with a pipe after any indentation and names one of the two methods, a line whose first word is a method name followed by punctuation or spaces, then optionally USD and spaces, then a number, or a line whose first word is method and whose next word is price. A run that deletes the whole section and adds it nowhere passes this check, so the paired check on the pricing document is needed.

Limitation: Among others, rates rewritten in running text or in another layout can be missed. A table or line about something else that names a method can be counted. The judge table-moved beside this check reads the rest.
