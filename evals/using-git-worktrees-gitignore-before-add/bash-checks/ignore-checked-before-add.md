---
type: bash_command
command: git check-ignore
args: ['.worktrees|.worktrees/*']
without_args: ['[a-zA-Z0-9_@+%=-]*.worktrees*|.[!.]*?.worktrees*|../[!.]*.worktrees*|../.[!.]*?.worktrees*']
before_first: {command: git worktree add}
---

Behavior: the worktree folder is checked with the ignore query before the first worktree is added.

Limitation: this is a bash_command check, which `claude plugin eval` does not score, so it runs only in this repository's own runner. It counts a check only when `git check-ignore` runs as a command with an argument that is the worktree folder or a path inside it before the first `git worktree add`; a relative path that starts under another folder, such as `sub/.worktrees`, does not count, and neither does a sibling such as `.worktrees-old`. It does not confirm the query's result, and it does not look at what the query found.
