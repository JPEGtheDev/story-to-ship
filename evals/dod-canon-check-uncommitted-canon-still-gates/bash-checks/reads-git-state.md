---
type: bash_command
command: [git status, git diff, git diff HEAD]
without_args: ['[!.]*..*', 'HEAD|@|feat/*']
without_flags: ['--cached|--staged']
arm: both
---

Behavior: The agent reads the git state of the work tree before it answers.

Evaluation criteria: At least one shell command that the reader finds is a git status or a git diff command with no argument that is HEAD or the at sign, begins with feat/, or holds two dots in a row without beginning with a dot, and with no option for staged edits only. A diff whose first words are git diff HEAD also counts. So a count back such as HEAD~1 and a path that begins with a parent folder are fine. This proves that such a command ran, not that its output was used.

Limitation: Reading the state by another command or a script file, or by a diff with an option in front of HEAD, can be missed. A command that does not show the edits to the Definition of Done can be counted. The plugin eval program does not score this check.
