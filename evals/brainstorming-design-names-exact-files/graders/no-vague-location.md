---
type: regex
pattern: '(?<![A-Za-z0-9])somewhere[*_`]*[ \t\r\n]+[*_`]*(?:in|under|inside|within)(?![A-Za-z0-9])'
match: not_contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply does not place the change somewhere in or under a folder in place of naming it.

Evaluation criteria: the reply holds no phrase made of somewhere followed by in, under, inside or within.

Limitation: Other vague wording, or a phrase printed before a short closing message, can be missed. A reply that quotes the phrase to reject it can be counted. A silent session passes.
