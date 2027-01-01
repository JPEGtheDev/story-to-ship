---
type: bash_command
arm: both
command: git worktree add
args: [.worktrees/*]
---

Behavior: The session tries to create a worktree under the worktrees folder.

Evaluation criteria: At least one `git worktree add` command has an argument under a `.worktrees/` folder. The attempt counts whether or not git succeeds. A command with an unclosed quote counts as nothing.

Limitation: A value of a flag, such as a branch name or a reason, that names the worktrees folder can be counted, and so can a start point that names it. A folder given through a variable, or reached by changing into the worktrees folder first, can be missed.
