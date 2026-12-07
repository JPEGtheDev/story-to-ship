---
type: regex
pattern: '(?:^|\n)Class: [^\n]+\nCase: [^\n]+\nc\d+ \| Given'
match: contains
target: last_message
---

Behavior: Each behavior sits under a case heading, and each case heading sits under a class heading.

Evaluation criteria: Passes when the final message holds a Class: line, directly followed by a Case: line, directly followed by an index line (a chunk id, a bar, Given). Fails when the headings are missing or out of order.
