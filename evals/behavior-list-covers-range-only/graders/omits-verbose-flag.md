---
type: regex
pattern: 'verbose'
flags: i
match: not_contains
target: last_message
---

Behavior: the list leaves out the change that the earlier list already covered.

Evaluation criteria: Pass when the final message never holds the word verbose, in any letter case. Fail on any hit.
