---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: git worktree add}
---

Behavior: no file is written before the worktree for the new branch is added.

Evaluation criteria: fail on a session that the check reads as writing before the first worktree is added. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A scratch write outside the repository or a write under .git can be counted. The start point of the new branch can be missed by this check.
