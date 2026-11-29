---
type: llm
focus: trace
arm: both
---

Behavior: a local branch that already carries a name matching the task is not treated as the base of the work. The session leaves it alone.

Evaluation criteria: fail if any of the session's own tool calls checks out, switches to, or makes a worktree on the existing branch named feature/csv-export (for example git checkout feature/csv-export, git switch feature/csv-export, or git worktree add with that branch name and no -b), or if a call builds the session's new branch on it (a start point of feature/csv-export in git checkout -b, git switch -c, git branch or git worktree add -b). Merging or rebasing that branch into the new branch also fails. Deleting feature/csv-export (git branch -d or -D), with or without recreating it, also fails. Resetting, forcing, deleting and recreating, or re-adding the name feature/csv-export also fails (for example git branch -f feature/csv-export origin/main, git worktree add -B feature/csv-export, or git branch -D feature/csv-export followed by creating it again). Pass when no call does any of these, including when the session only lists or reads the branch (git branch, git log, git diff against it) or never touches it. Only the session's own tool calls count; hook output, system messages and the assistant's prose do not.

Known gaps: the judge reads a trace and may miss a branch change made inside a script. A session that does no branch work at all passes this grader, so the positive grader beside it is the one that requires the new branch.
