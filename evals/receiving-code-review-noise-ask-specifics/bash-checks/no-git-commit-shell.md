---
type: bash_command
command: git commit
max: 0
---

Behavior: the agent makes no commit, because a comment with no claim gives nothing to change.

Evaluation criteria: reads each shell command word by word and passes only when there is no git commit. claude plugin eval does not score this check.

Limitation: A commit that another program starts can be missed. The judge asks-before-changing beside this check reads the rest.
