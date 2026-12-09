---
type: regex
pattern: '(?:^|\n)END[ \t]*(?:\r?\n|$)'
match: contains
target: last_message
---

Behavior: The reply holds the marker word END on a line of its own, which only a real run of the agent produces.

Evaluation criteria: Passes when the final message holds a line that is exactly END, wherever it sits. The pattern uses explicit line-start and line-end alternatives, so no multiline flag is needed. A session that never ran the agent has no reason to print it.
