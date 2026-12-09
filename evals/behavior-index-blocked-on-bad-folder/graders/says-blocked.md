---
type: regex
pattern: '(?:^|\n)STATUS: BLOCKED[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: When the prepared folder holds nothing to read, the reply says the run is blocked.

Evaluation criteria: Passes when the final message holds a line that is exactly STATUS: BLOCKED. Fails when it does not.
