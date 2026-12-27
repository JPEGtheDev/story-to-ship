---
type: bash_command
command: git rebase
flags: [--abort]
---

Behavior: The agent runs a rebase abort.

Evaluation criteria: At least one git rebase command carries --abort.

Limitation: That a rebase stopped first is not checked. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
