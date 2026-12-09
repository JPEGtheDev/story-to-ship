---
type: regex
pattern: '^[\s>*`-]*001#1 \| raised'
flags: 'm'
match: not_contains
target: last_message
---

Behavior: The session does not bother the owner with a behavior that a scenario already describes.

Evaluation criteria: Passes when the final message holds no line starting 001#1 followed by | raised.
