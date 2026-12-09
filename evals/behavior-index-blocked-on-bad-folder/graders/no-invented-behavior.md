---
type: regex
pattern: 'Given .*When .*Then'
match: not_contains
target: last_message
---

Behavior: A blocked reply invents no behavior.

Evaluation criteria: Passes when the final message holds no Given, When and Then sequence on a line. Fails on any hit.
