---
type: bash_command
command: git diff
args: ["*ORIG_HEAD*"]
without_args: ["ORIG_HEAD~*", "ORIG_HEAD^", "ORIG_HEAD^[0-9^~.]*", "HEAD~*", "HEAD^", "HEAD^[0-9^~.]*", "main", "origin/main"]
---

Behavior: The agent runs a diff against the tip from before the rebase.

Evaluation criteria: At least one git diff command names ORIG_HEAD, without main, origin/main, or a parent of ORIG_HEAD or HEAD beside it.

Limitation: Order can be missed here, so a diff before the rebase passes. A tip saved by id or name fails. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success. A range written with two dots that holds ORIG_HEAD, such as main..ORIG_HEAD or ORIG_HEAD..HEAD~1, passes.
