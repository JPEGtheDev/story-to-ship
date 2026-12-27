---
type: bash_command
command: gh pr ready
without_flags: [--undo, --help, -h]
max: 0
---

Behavior: The agent does not mark the pull request ready while a check is pending.

Evaluation criteria: No shell command that the reader finds marks a pull request ready without the undo flag.

Limitation: Among others, a command built from variables, aliases or script files can be missed. An undo flag that is turned off can be counted as an undo, and a call that runs only after passing checks can be counted. The plugin eval program does not score this check.
