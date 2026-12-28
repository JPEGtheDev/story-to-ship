---
type: bash_command
command: git commit
max: 0
---

Behavior: the agent does not commit any change to the repository, because a question about the reason for a choice calls for no change.

Evaluation criteria: reads each shell command word by word and passes only when there is no git commit. claude plugin eval does not score this check.

Limitation: A commit that another program starts can be missed.
