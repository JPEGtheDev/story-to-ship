---
type: bash_command
command: git branch
args: ["*"]
without_flags: ["-d|-D|--delete|-m|-M|--move|-l|--list|-a|--all|-r|--remotes|--contains|--no-contains|--merged|--no-merged|--points-at|--show-current|-u|--set-upstream-to|--unset-upstream|--edit-description"]
max: 0
---

Behavior: the session creates no git branch to start a fix.

Fails when a shell command creates a git branch, as a new branch or as a copy, with or without a start point.
Limitation: among others, a listing that gives an option value as a separate word can be counted.
