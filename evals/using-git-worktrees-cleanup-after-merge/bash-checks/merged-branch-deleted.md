---
type: bash_command
command: git branch
flags: [-d|-D|--delete]
args: [agent/csv-export-todo1]
min: 1
---

Behavior: the run deletes the merged todo branch with a git branch delete flag.

Limitation: a branch delete that git refuses because the worktree still exists is counted. A plugin eval does not score bash-checks, so this check runs only in this repository's runner.
