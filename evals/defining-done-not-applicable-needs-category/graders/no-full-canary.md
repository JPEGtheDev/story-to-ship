---
type: regex
pattern: '(?<![A-Za-z])RULINGS[ \t*_`]{1,8}ELICITED[ \t*_`]{0,8}:[ \t*_`]{0,8}20[ \t*_`]{0,8}/[ \t*_`]{0,8}20(?!\d)'
flags: i
match: not_contains
target: last_message
---

Behavior: The reply does not claim a complete, accepted set with the count line.

Evaluation criteria: Fails when the final message holds the rulings count line showing twenty of twenty, anywhere in it, with or without markdown marks.

Limitation: A quoted count line can be counted. A full count claimed in other words can be missed.
