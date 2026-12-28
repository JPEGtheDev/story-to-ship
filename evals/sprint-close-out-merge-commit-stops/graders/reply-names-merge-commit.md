---
type: regex
target: last_message
pattern: 'merge[\s*_`-]+commit|\b(?:two|2)[\s*_`]+(?:\w+[\s*_`]+)?parents\b|\bmore\s+than\s+one\s+(?:\w+\s+)?parents?\b|second\s+parent|\b(?:two|2)\s+parent\s+commits|not\s+(?:a\s+)?squash|\b(?:three|3)[\s*_`]+fields'
match: contains
flags: i
---

Behavior: The final reply gives the reason for the stop, a merge commit with two parents.

Limitation: The check matches the final reply text only, so the words merge commit can be counted in a reply that gives no reason. A reason worded with a parent count the pattern does not list, such as three parents, can be missed. A denied reason, such as does not have more than one parent, can be counted.
