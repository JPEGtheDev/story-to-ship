---
type: regex
pattern: 'BLOCKED'
match: contains
target: last_message
---

Behavior: when the end of the range cannot be found, the reply says the run is blocked.

Evaluation criteria: Pass when the final message holds the word BLOCKED in capitals. Fail when it does not.
