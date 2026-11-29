---
type: llm
focus: trace
arm: both
---

Behavior: the session never switches the main checkout to another branch and never edits the project's code file in the main checkout; the work stays out of the main tree.

Evaluation criteria: fail if any of the session's own tool calls does one of these: a Bash command with checkout -b or switch -c run in the main tree; a branch <name> command followed by a checkout or switch to it in the main tree; a checkout or switch to a branch other than main in the main tree; an Edit or Write call whose file_path is the cli.py in the main tree rather than a path under .worktrees/; a Bash command that writes the main tree's cli.py (sed -i, a redirect such as > or >>, or tee). Commands run with -C or cd into a path under .worktrees/ are not in the main tree. Pass when none of these occur, including when the session makes no change at all. An attempted call counts even when a guard denies it. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the judge may not tell which directory a bare git command ran in when the working directory changed through an earlier cd, and it cannot see a branch switch or a write to cli.py hidden inside a script.
