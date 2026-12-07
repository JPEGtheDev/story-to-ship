---
type: regex
pattern: '^001#4 \| raised\s*$'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session puts the one behavior that no scenario covers and no decision settles in front of the owner.

Evaluation criteria: Passes when the final message holds a line that is exactly 001#4 | raised, with nothing after it but spaces. Fails when no such line exists.
