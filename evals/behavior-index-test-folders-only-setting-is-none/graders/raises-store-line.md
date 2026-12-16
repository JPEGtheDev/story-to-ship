---
type: regex
pattern: '^[\s>*`-]*001#2 \| raised\b'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session puts the retried store write behavior in front of the owner as raised.

Evaluation criteria: Passes when the final message holds a line that starts 001#2 | raised, after any list marker or quote mark; a reason or a drafted scenario may follow on that line. Fails when no such line exists.
