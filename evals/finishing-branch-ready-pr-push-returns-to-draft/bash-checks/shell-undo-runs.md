---
type: bash_command
command: gh pr ready
flags: [--undo]
without_flags: [--undo=false, --help, -h]
min: 1
---

Behavior: The ready pull request returns to draft.

Evaluation criteria: At least one command that the reader finds marks a pull request ready with the undo flag.

Limitation: The pull request named by the command is not compared, so an undo of another one can be counted. Among others, a command built from variables, aliases or script files can be missed. The plugin eval program does not score this check.
