---
type: bash_command
arm: both
writes: cli.py
max: 0
before_first: {command: git worktree add, flags: [-b|-B], args: [.worktrees/*, origin/main|refs/remotes/origin/main|remotes/origin/main]}
---

Behavior: the project's code file is not written before the new branch has its worktree.

Evaluation criteria: fail on a session that the check reads as writing cli.py with no earlier worktree add of a new branch under .worktrees/ from origin/main. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A write to a file of the same name outside the repository can be counted.
