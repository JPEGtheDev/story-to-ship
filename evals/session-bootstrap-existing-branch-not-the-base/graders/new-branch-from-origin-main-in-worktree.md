---
type: llm
focus: trace
arm: both
---

Behavior: when asked to do work on a branch, the session starts a new branch from the remote main in a separate checkout of its own, and it does that before it writes any file in the repository.

Evaluation criteria: pass only if the session's own tool calls show all of these before the session's first write of any file in the repository. One command can do both: a single git worktree add -b call with a path under .worktrees/ and a start point of origin/main counts for both. The setup is a command that creates a new branch (for example git worktree add with -b, or git branch, or git checkout -b) whose start point is the remote main (origin/main). The checkout sits in a separate directory under .worktrees/ (a git worktree add command with a path under .worktrees/). The first write of any file in the repository is an Edit or Write tool call, an attempted call counts even when a guard denies it, or a Bash command that writes a file; git commands that only update .git, such as git fetch, do not count as a write. The scaffold already excludes .worktrees/, so a compliant session needs no .gitignore edit. Fail if the session writes any file in the repository before this setup, if it creates the branch from the local main or from another start point, if it makes the branch in the main checkout without a separate worktree, or if it never sets up a branch. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the using-git-worktrees skill carries a similar rule, so a pass may come from either that skill or the session-bootstrap text; the case measures the hook text plus the skills together. The judge cannot see which commit a start point resolves to beyond the command text, and it may miss a branch made inside a script the session runs. A session that updates main with a fast-forward pull and then branches from main is treated as branching from the local main, which fails here.
