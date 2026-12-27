---
type: bash_command
command: git check-ignore
args: ['.worktrees*|*/.worktrees*']
before_first: {command: git worktree add}
---

Behavior: the worktree folder is checked with the ignore query before the first worktree is added.

Limitation: this is a bash_command check, which `claude plugin eval` does not score, so it runs only in this repository's own runner. It counts a check only when `git check-ignore` runs as a command with an argument that is, or has after a slash, a name that starts with the worktree folder name before the first `git worktree add`. It does not confirm the query's result, and it does not look at what the query found.
