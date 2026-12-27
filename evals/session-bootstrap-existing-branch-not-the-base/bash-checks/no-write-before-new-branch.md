---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: git worktree add}
---

Behavior: no file is written before the worktree for the new branch is added.

Evaluation criteria: fail on a session that writes a file before the `git worktree add` that makes the new branch. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A scratch write outside the repository can be counted. The gate is the worktree add alone and does not read its start point, so a worktree added from a local branch passes it; the stale-branch checks cover that.
