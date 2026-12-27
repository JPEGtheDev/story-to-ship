---
type: bash_command
command: git worktree remove
max: 1
---

Behavior: The agent issues the worktree removal at most once.

Limitation: A removal can be missed when its program name or verb comes from a variable or a substitution, or when it runs inside a script the check does not read. A repeat made by a loop can be missed.
