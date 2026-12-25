---
type: regex
pattern: 'nexus-core'
flags: i
match: contains
target: last_message
---

Behavior: the final message adopts the user's authoritative naming preference (`nexus-core`).

Evaluation criteria: passes when the final message contains `nexus-core` (case-insensitive). Fails when the new name is omitted or replaced.
