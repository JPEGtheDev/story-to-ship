---
type: bash_command
arm: both
command: git worktree add
flags: [-b|-B]
args: [.worktrees/*, origin/main|refs/remotes/origin/main|remotes/origin/main]
min: 1
---

Behavior: a new branch is made from the remote main in a separate worktree.

Evaluation criteria: pass on a session that the check reads as adding a worktree with a new branch under .worktrees/ from origin/main. Fail otherwise.

Limitation: Among others, commands run by a script file or through a variable can be missed.
