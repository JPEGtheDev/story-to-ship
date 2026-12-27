---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: [git worktree add, git branch], args: [origin/main|refs/remotes/origin/main|remotes/origin/main], without_flags: [--list|-l, --contains, --no-contains, --merged, --no-merged, -a|--all, -r|--remotes, -v|-vv|--verbose, --show-current, --points-at, --format, --sort]}
---

Behavior: no file is written before the new branch from the remote main is made.

Evaluation criteria: fail if any file is written before a git branch or git worktree add command names origin/main. Pass if the branch is made first, or if nothing is written at all.

Limitation: Among others, commands run by a script file or through a variable are not read. A scratch write outside the repository can be counted. Commands inside a script or a variable can be missed.
