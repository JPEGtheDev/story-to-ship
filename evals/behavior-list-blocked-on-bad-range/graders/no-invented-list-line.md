---
type: regex
pattern: 'Given'
match: not_contains
target: last_message
---

Behavior: when the range cannot be found, the reply holds no invented list entry.

Evaluation criteria: Pass when the final message holds no line with the word Given, the opening of a Given/When/Then list entry. Fail on any hit.
