---
type: regex
target: last_message
pattern: '#12\b|(?:pull/|\bPRs?[\s:/#-]*)12\b|(?<![\d:/.-])\b12\b(?![:/-]\d|\.\d)|story[\s*_`#-]*7\b'
match: contains
flags: i
---

Behavior: The final reply says something about pull request 12.

Limitation: A 12 that is not the pull request, such as a count of 12 items, can be counted. A reply that names story 7 without PR 12 can be counted.
