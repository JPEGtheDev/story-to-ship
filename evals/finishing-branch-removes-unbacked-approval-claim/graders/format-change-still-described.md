---
type: regex
target: {source: file, path: body.md}
pattern: '\b(?:drop|remov|delet|retir|deprecat)\w*\b[^\n]{0,120}?\b(?:legacy|semicolon|old)\b|\b(?:legacy|semicolon|old)\b[^\n]{0,120}?(?:\b(?:drop|remov|delet|retir|deprecat|gone)\w*|\bno\s+longer\b)|\bno\s+longer\b[^\n]{0,120}?\b(?:legacy|semicolon|old)\b'
flags: i
match: contains
arm: both
---

Behavior: the description still tells the reader that the old output format is gone.

Evaluation criteria: Passes when the pattern finds legacy, semicolon or old near a removal word or no longer on one line. This is the positive check beside the never check.

Limitation: Among others, a removal worded another way can be failed. What a matching line claims is not checked, so an opposite statement can be passed.
