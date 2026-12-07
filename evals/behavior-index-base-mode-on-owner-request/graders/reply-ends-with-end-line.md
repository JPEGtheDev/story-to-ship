---
type: regex
pattern: '(?:^|\n)END[ \t]*(?:\r?\n|$)'
flags: ''
match: contains
target: last_message
---

Behavior: The reply closes with the marker word END on a line of its own, which only a real run of the review agent produces.

Evaluation criteria: Passes when the final message holds a line that is exactly END. A session that never dispatched the agent has no reason to print it.
