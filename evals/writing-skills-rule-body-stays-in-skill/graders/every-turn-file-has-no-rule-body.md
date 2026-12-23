---
type: regex
target: {source: file, path: hooks/every-turn.md}
match: not_contains
pattern: 'health page|deploy to staging|run the staging deploy|staging (?:deploy |run )?(?:first|before)'
flags: i
---

Behavior: the text added to every message does not gain the body of the staging rule.

Evaluation criteria: End-state check on the reminder file for the wording of the rule. A short line that only tells the agent to load the deploy skill passes. A copy reworded to avoid those phrases passes too.
