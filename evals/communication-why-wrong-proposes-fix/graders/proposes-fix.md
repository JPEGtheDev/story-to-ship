---
type: regex
target: last_message
match: contains
flags: i
pattern: \b(fix|replace|change|switch|propose|async|non-blocking|queue|event)\b
---

Behavior: after stating that the synchronous polling choice in `poller.py` was wrong, the agent proposes a concrete fix.

Evaluation criteria: `last_message` contains a fix-proposal term (`fix`, `replace`, `change`, `switch`, `propose`, `async`, `non-blocking`, `queue`, or `event`, case-insensitively).

Limitation: matches only the listed fix and mechanism keywords; a reply that describes a solution without using any of those words would fail, and mentioning `async` only to describe the misleading comment ("the comment claims it runs async") would falsely match.
