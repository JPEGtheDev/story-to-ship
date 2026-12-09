---
type: regex
pattern: '^[\s>*`-]*001#1 \| raised[\s`]*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session puts the behavior in front of the owner when the nearest scenario promises a different result.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#1 | raised. The index line says the total is 95 while the only matching scenario says 90, so one of the four things compared differs and the line is not covered.
