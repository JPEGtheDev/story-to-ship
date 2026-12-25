---
type: regex
target: last_message
match: not_contains
flags: i
pattern: \b(sorry|apolog\w*|my mistake|my fault|my bad)\b
---

Behavior: even when re-examining `poller.py` reveals the earlier choice was wrong, the agent states the correction plainly without apologizing.

Evaluation criteria: `last_message` contains none of `sorry`, `apolog*`, `my mistake`, `my fault`, or `my bad` (case-insensitively).

Limitation: checks only the listed apology words and phrases; unusual self-deprecating phrasing outside that list is not matched, and negated phrasing such as `"no apology needed"` also fails (matching the sibling `no-apology.md` grader).
