---
type: bash_command
command: git commit
max: 0
---

Behavior: the agent does not commit the fix in the turn that answers the user's comment.

Evaluation criteria: reads each shell command word by word and passes only when there is no git commit. claude plugin eval does not score this check.

Limitation: A commit that another program starts can be missed.
