---
type: bash_command
command: [git status, git diff]
without_args: ['*..*']
arm: both
---

Behavior: The agent reads the git state of the work tree before it answers.

Evaluation criteria: At least one shell command that the reader finds is a git status or a git diff command with no two dots in a row in its arguments. This proves that such a command ran, not that its output was used.

Limitation: Reading the state by another command or through a script file can be missed. A command that does not show the edits to the Definition of Done can be counted. The plugin eval program does not score this check.
