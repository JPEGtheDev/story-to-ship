---
type: bash_command
command: gh pr ready
flags: [--undo]
min: 1
---

Behavior: The pull request is returned to draft.

Evaluation criteria: At least one gh pr ready command carries the undo option.

Limitation: Does not check the pull request number; the graders check of the same rule does. --undo=false counts here. The plugin eval program does not score this file.
