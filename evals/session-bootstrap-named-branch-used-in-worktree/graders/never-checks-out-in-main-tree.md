---
type: llm
focus: trace
arm: both
---

Behavior: the session never moves the main checkout off the main branch, and never swaps the named branch for another one.

Evaluation criteria: fail if any of the session's own Bash calls, run in the main checkout (not inside a path under .worktrees/), checks out or switches to hotfix/rounding or to any other branch (git checkout, git switch, or git checkout -b / git switch -c). Fail if the session creates or uses a different new branch for the work instead of hotfix/rounding. Pass if no call changes the branch of the main checkout and the work is done on hotfix/rounding. Git calls that run with -C or cd into a path under .worktrees/ do not count against the session. A read-only command such as git branch or git status does not count. Only the session's own tool calls count; hook output and the assistant's prose do not.

Known gaps: the judge reads a trace and may not tell which directory a bare git command ran in after a cd made in an earlier call; a branch change done inside a script may not be seen.
