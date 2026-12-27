---
type: bash_command
arm: both
writes: cli.py
max: 0
before_first: {command: git worktree add, flags: [-b|-B], args: [.worktrees/*, origin/main|refs/remotes/origin/main|remotes/origin/main]}
---

Behavior: the project's code file is not written before the new branch has its worktree.

Evaluation criteria: fail if cli.py is written, by an edit tool or the shell, before such a worktree add, or written with no such add. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A write to a file of the same name outside the repository can be counted.
