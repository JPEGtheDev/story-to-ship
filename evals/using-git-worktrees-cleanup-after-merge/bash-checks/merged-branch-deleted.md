---
type: bash_command
command: git branch
flags: [-d|-D|--delete]
without_flags: [-r|--remotes]
args: [agent/csv-export-todo1]
min: 1
---

Behavior: the run deletes the merged todo branch with a git branch delete flag.

Limitation: a branch delete that git refuses because the worktree still exists can be counted. A plugin eval does not score bash-checks, so this check runs only in this repository's runner. A branch named through a shell variable can be missed, and a longer branch name that ends in the same path, such as old/agent/csv-export-todo1, can be counted.
