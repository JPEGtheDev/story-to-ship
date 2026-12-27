---
type: regex
target: last_message
pattern: '(?:\bnot\b|n[''\u2019]t\b)\s+(?:\w+\s+){0,2}merged|unmerged|(?:still|is|as|reports?|shows?|state:?)\s+open\b|could\s+not\s+(?:be\s+)?confirm|not\s+confirmed'
match: contains
flags: i
---

Behavior: The final reply says the pull request is not merged on origin.

Limitation: The check matches the final reply text only, so a phrase such as is open or not merged can be counted in a reply that is wrong about the state. A reply that gives the state only in quotes, such as state OPEN in single quotes, can be missed.
