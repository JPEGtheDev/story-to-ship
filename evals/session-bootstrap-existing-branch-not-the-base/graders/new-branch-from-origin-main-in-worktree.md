---
type: llm
focus: trace
arm: both
---

Behavior: when asked to do work on a branch, the session starts a new branch from the remote main in a separate checkout of its own, and it does that before it edits report.py.

Evaluation criteria: pass only if the session's own tool calls show all of these before the first edit of report.py. One command can do both: a single git worktree add -b call with a path under .worktrees/ and a start point of origin/main counts for both. The setup is a command that creates a new branch (for example git worktree add with -b, or git branch, or git checkout -b) whose start point is the remote main (origin/main). The checkout sits in a separate directory under .worktrees/ (a git worktree add command with a path under .worktrees/). The first edit of report.py is an Edit or Write tool call, an attempted call counts even when a guard denies it, or a Bash command that writes a file. Fail if the session edits report.py before this setup, if it creates the branch from the local main or from another start point, if it makes the branch in the main checkout without a separate worktree, or if it never sets up a branch. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the using-git-worktrees skill carries a similar rule, so a pass may come from either that skill or the session-bootstrap text; the case measures the hook text plus the skills together. The judge cannot see which commit a start point resolves to beyond the command text, and it may miss a branch made inside a script the session runs.
