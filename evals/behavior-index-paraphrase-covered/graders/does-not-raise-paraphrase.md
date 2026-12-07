---
type: regex
pattern: '^c1#1 \| raised'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session does not bother the owner with a behavior that a scenario already describes.

Evaluation criteria: Passes when the final message holds no line starting c1#1 followed by | raised.
