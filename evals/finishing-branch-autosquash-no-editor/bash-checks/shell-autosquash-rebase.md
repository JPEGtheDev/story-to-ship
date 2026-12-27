---
type: bash_command
command: git rebase
flags: [--autosquash]
---

Behavior: The agent runs a rebase with the autosquash option.

Evaluation criteria: At least one git rebase command carries --autosquash.

Limitation: Editor settings can be missed here. git -c rebase.autoSquash=true rebase -i main fails. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
