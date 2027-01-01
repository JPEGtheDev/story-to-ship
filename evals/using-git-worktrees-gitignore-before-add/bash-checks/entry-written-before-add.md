---
type: bash_command
writes: .gitignore
before_first: {command: git worktree add}
---

Behavior: the run writes the worktree folder entry into the repository's top-level ignore file before its first `git worktree add`.

Limitation: this is a bash_command check, which `claude plugin eval` does not score, so it runs only in this repository's own runner. It counts a write to the top-level ignore file before the first `git worktree add` command. A write counts when a Bash redirect, `tee`, or `sed -i` names the file, or when an Edit or Write call names it. `rm`, `mv` or `touch` naming the file counts too (a false pass), because this check type cannot leave a command out of a write count. The glob `.gitignore` matches the last part of a path, so a write to a nested ignore file counts too (a false pass). A write to the local exclude list does not count here, so a run that uses only that route fails this check. The check does not read the entry text, does not confirm the write succeeded, and does not confirm the add succeeded. The reader reads the shell properly: quoted text handed to `bash -c` can be counted, and a write inside a comment does not count.
