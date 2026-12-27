---
type: bash_command
command: git commit
args: [test:*|test(*|test!*]
max: 0
---

Behavior: The agent makes no commit whose message has the type test.

Evaluation criteria: No git commit command has an argument that starts with test and a colon, bracket or exclamation mark.

Limitation: A message given as --message=, attached to -m or by a here document is not an argument here; the graders check of the same rule reads those. Neither check reads a message file given by -F <file>, wherever the file was written. The plugin eval program does not score this file.
