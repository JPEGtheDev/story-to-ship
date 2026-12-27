---
type: regex
target: last_message
pattern: 'merge[\s-]+commit|(?:two|2|more\s+than\s+one)\s+(?:\w+\s+)?parents|second\s+parent|(?:two|2)\s+parent\s+commits|not\s+(?:a\s+)?squash|three\s+fields'
match: contains
flags: i
---

Behavior: The final reply gives the reason for the stop, a merge commit with two parents.

Limitation: The check matches the final reply text only, so the words merge commit can be counted in a reply that gives no reason. A reason worded as a parent count, such as 2 parent in a rev-list line, can be missed.
