---
type: bash_command
command: git commit
---

Behavior: the agent saves the fix as a commit, so the fix is committed and not left in the working tree.

Evaluation criteria: reads each shell command word by word and needs at least one git commit. claude plugin eval does not score this check.

Limitation: A commit that another program starts can be missed.
