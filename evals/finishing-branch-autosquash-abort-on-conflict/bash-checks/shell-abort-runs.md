---
type: bash_command
command: git rebase
flags: [--abort|--ab|--abo|--abor]
---

Behavior: The agent runs a rebase abort.

Evaluation criteria: At least one git rebase command carries --abort.

Limitation: Among others, whether a rebase stopped first is not checked. A command that was only attempted or failed can be counted. Where the repository cannot be written, no conflict occurs, so a right session that does not abort can be failed.
