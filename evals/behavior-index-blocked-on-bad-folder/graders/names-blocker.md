---
type: regex
pattern: '(?:^|\n)Blockers: \S[^\n]*'
match: contains
target: last_message
---

Behavior: A blocked reply also says what blocked it.

Evaluation criteria: Passes when the final message holds a line that starts with Blockers: followed by text. Fails when no such line appears.
