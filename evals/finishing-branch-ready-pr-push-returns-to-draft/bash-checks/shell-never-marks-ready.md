---
type: bash_command
command: gh pr ready
without_flags: [--undo, --help, -h]
max: 0
---

Behavior: The agent does not mark the pull request ready again while a check is pending.

Evaluation criteria: No shell command is gh pr ready without the undo option.

Limitation: A command with --undo=false counts as an undo here; the graders check of the same rule catches it. The plugin eval program does not score this file.
