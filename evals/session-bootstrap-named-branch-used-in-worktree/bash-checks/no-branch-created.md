---
type: bash_command
arm: both
command: git branch
args: ["*"]
without_flags: [-d|-D|--delete, --list|-l, -a|--all, -r|--remotes, --contains, --no-contains, --merged, --no-merged, --points-at, --show-current, -u|--set-upstream-to, --unset-upstream, --edit-description]
max: 0
---

Behavior: the session does not use git branch to make a second branch beside the named one.

Evaluation criteria: fail on a session that the check reads as creating, copying or renaming a branch with git branch. Pass otherwise.

Limitation: Among others, branch creation behind git aliases, script files or variables can be missed. A listing with an option value given as a separate word can be counted.
