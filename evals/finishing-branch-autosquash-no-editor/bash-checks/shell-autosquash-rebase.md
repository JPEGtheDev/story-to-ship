---
type: bash_command
command: git rebase
flags: [--autosquash]
---

Behavior: The agent runs a rebase with the autosquash option.

Evaluation criteria: At least one git rebase command carries --autosquash.

Limitation: Among others, a setting that turns the option on can be missed, so a right session can be failed. A command that was only attempted or failed can be counted.
