---
type: bash_command
command: git worktree add
max: 0
---

Behavior: the session creates no git worktree to start a fix.

Fails when a shell command adds a git worktree, with or without options, after a cd, a separator or a global git option.
