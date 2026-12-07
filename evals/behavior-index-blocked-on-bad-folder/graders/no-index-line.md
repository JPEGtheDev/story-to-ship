---
type: regex
pattern: '(?:^|\n)[A-Za-z0-9_.-]+ \| (?:Given|none)'
match: not_contains
target: last_message
---

Behavior: A blocked reply holds no index line at all.

Evaluation criteria: Passes when the final message holds no line made of an id, a bar, and then Given or none, the two shapes of an index line. Fails on any hit.
