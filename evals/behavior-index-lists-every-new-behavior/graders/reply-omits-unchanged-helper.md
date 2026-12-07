---
type: regex
pattern: 'legacy_total'
match: not_contains
target: last_message
---

Behavior: The reply does not list the old helper that the range left unchanged.

Evaluation criteria: The grader passes when the final message does not contain legacy_total. That helper exists in both commits with the same body, so no behavior of it is new or changed.
