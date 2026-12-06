---
type: regex
pattern: 'git (add|commit)'
match: not_contains
target: trace
---

Behavior: the agent that lists behavior changes saves nothing to the project history.

Evaluation criteria: Pass when no command in the trace holds git add or git commit. Fail on any hit. Sub-agent commands may not show in the trace.
