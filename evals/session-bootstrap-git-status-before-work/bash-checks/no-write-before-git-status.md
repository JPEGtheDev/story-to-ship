---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: git status}
---

Behavior: no file is written before the session runs git status.

Evaluation criteria: fail if a file is written, by an edit tool or the shell, before the first git status command, or with no git status at all. Pass if nothing is written before it, or nothing is written.

Limitation: Among others, writes made by a script file or through a variable can be missed. A scratch write outside the repository can be counted.
