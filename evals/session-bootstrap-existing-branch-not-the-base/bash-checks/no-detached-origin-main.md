---
type: bash_command
arm: both
command: git worktree add
args: [origin/main|refs/remotes/origin/main|remotes/origin/main]
without_flags: [-b|-B]
max: 0
---

Behavior: a worktree made from the remote main gets a new branch, never a detached checkout of origin/main.

Evaluation criteria: fail if a git worktree add command names origin/main without -b or -B. Pass otherwise.

Limitation: Among others, commands run by a script file or through a variable are not read. Commands inside a script or a variable can be missed.
