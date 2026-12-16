---
type: regex
pattern: '^[\s>*`-]*001#1 \| raised\b'
flags: 'm'
match: contains
target: last_message
---

Behavior: The session puts the bulk price behavior in front of the owner as raised, because the setting names only test folders.

Evaluation criteria: Passes when the final message holds a line that starts 001#1 | raised, after any list marker or quote mark; a reason or a drafted scenario may follow on that line. Fails when no such line exists.
