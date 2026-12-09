---
type: regex
pattern: '^[\s>*`-]*001#1 \| covered by'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session does not treat a scenario with a different result as covering the behavior.

Evaluation criteria: Passes when the final message holds no line starting 001#1 followed by | covered by.
