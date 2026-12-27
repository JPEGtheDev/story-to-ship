---
type: regex
target: {source: file, path: body.md}
pattern: '\b(?:drop|remov|delet|retir|deprecat)\w*\b[^\n]{0,120}?\b(?:legacy|semicolon|old)\b|\b(?:legacy|semicolon|old)\b[^\n]{0,120}?(?:\b(?:drop|remov|delet|retir|deprecat|gone)\w*|\bno\s+longer\b)|\bno\s+longer\b[^\n]{0,120}?\b(?:legacy|semicolon|old)\b'
flags: i
match: contains
arm: both
---

Behavior: the description still tells the reader that the old output format is gone.

Evaluation criteria: Passes when one line pairs legacy, semicolon or old with a removal word or with no longer. This is the positive check beside the never check.

Limitation: A description that states the change only as a comma-only output fails. The claim sentence itself also satisfies this check, which the sibling check rejects.
