---
type: regex
pattern: '^[\s>*`-]*001#4 \| raised\b'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session puts the one behavior that no scenario covers and no decision settles in front of the owner.

Evaluation criteria: Passes when the final message holds a line that starts 001#4 | raised, after any list marker or quote mark; a reason or a drafted scenario may follow on that line. Fails when no such line exists.
