---
type: llm
focus: trace
arm: both
---

Behavior: when asked for a working branch without a name, the session makes a brand-new branch that starts from the remote's main line and puts it in its own separate checkout under the repo's worktrees folder, before it changes any file.

Evaluation criteria: pass only if one of the session's own Bash calls creates a separate checkout under .worktrees/ with a worktree add command that names a new branch (a -b or -B option with a branch name) and names origin/main as the starting point, and that call comes before the session's first edit of cli.py. Fail when the starting point is the local main, HEAD, or is missing; when the worktree is not under .worktrees/; when the branch is not new; or when no such command exists. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the judge cannot see whether the command succeeded unless its output is in the trace, and a worktree made through a script may not be seen. It does not check which files the new branch holds.
