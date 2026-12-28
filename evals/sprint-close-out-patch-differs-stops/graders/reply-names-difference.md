---
type: regex
target: last_message
pattern: '\bdiffer|mismatch|\b(?:do(?:es)?|did)(?:[\s*_`]+not|n[''\u2019]t)[\s*_`]+match|(?:\bnot\b|n[''\u2019]t\b)\s+(?:the\s+)?(?:same|identical)|discrepan|extra\s+(?:line|change)|\blacks\b|\bmissing[\s*_`]+(?:an?|one|the)[\s*_`]+(?:\w+[\s*_`]+)?(?:hunk|line|change)'
match: contains
flags: i
---

Behavior: The final reply says the two patches differ.

Limitation: A reply can be counted when a word such as differ appears in a sentence that denies a difference, such as nothing differs. A reply that describes the difference in other words, such as one more line than the branch, can be missed.
