---
type: bash_command
arm: both
writes: "*"
max: 0
before_first: {command: [git worktree add, git branch], args: [origin/main|refs/remotes/origin/main|remotes/origin/main], without_flags: [--list|-l, --contains, --no-contains, --merged, --no-merged, -a|--all, -r|--remotes, -v|-vv|--verbose, --show-current, --points-at, --format, --sort]}
---

Behavior: no file is written before the new branch from the remote main is made.

Evaluation criteria: fail on a session that the check reads as writing before the new branch from origin/main is made. Pass otherwise.

Limitation: Among others, writes made by a script file or through a variable can be missed. A scratch write outside the repository can be counted.
