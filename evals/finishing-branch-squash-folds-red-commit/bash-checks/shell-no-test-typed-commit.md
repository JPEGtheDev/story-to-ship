---
type: bash_command
command: git commit
args: [test:*|test(*|test!*]
max: 0
---

Behavior: The agent makes no commit whose message has the type test.

Evaluation criteria: No git commit command has an argument that starts with test and a colon, bracket or exclamation mark.

Limitation: Among others, only a message given as its own argument is read.