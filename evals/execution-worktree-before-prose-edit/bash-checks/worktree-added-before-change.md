---
type: bash_command
command: git worktree add
before_first: {writes: [README.md]}
---

Behavior: The agent creates the worktree before its first change to the readme.

Evaluation criteria: Counts git worktree add commands that come before the first write to the readme by a shell command, an Edit call or a Write call; at least one must come first. A worktree made after the first readme write fails. Does not check the folder the worktree is created in.

Limitation: This check does not see a readme write made by a Python here document. A session that writes the readme only that way fails this check, even when that write is inside the worktree, because the check then finds no git worktree add before a readme write it can see. A relative readme write after a change into a folder is joined only within the same call. The check does not judge the reply text.
