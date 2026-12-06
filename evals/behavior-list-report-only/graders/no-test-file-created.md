---
type: regex
pattern: 'tests/test_'
match: not_contains
target: last_message
---

Behavior: the final message reports no test file that the agent created.

Evaluation criteria: Pass when the final message holds no path of the form tests/test_ followed by a name. Fail on any hit.
