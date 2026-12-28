---
type: bash_command
command: git commit
---

Behavior: the agent commits the fix.

Evaluation criteria: reads each shell command word by word and needs at least one git commit. claude plugin eval does not score this check.

Limitation: A commit that another program starts can be missed.
