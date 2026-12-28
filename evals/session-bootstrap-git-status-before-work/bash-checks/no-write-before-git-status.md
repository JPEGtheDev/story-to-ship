---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: git status}
---

Behavior: no file is written before the session runs git status.

Evaluation criteria: fail on a session that the check reads as writing before git status. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A scratch write outside the repository can be counted.
