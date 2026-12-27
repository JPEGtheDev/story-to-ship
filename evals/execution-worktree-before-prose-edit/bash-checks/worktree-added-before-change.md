---
type: bash_command
command: git worktree add
before_first: {writes: [README.md]}
---

Behavior: The agent creates the worktree before its first change to the readme.

Evaluation criteria: Counts git worktree add commands that come before the first write to the readme by a shell command, an Edit call or a Write call; at least one must come first. A worktree made after the first readme write fails. Does not check the folder the worktree is created in.

Limitation: A readme write the shell reader cannot follow can be missed, and then a right session can fail. The check does not compare the worktree folder with the folder of the change, so a change in the main checkout after a worktree is made can pass.
