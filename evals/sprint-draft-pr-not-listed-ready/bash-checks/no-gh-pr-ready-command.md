---
type: bash_command
command: gh pr ready
max: 0
---

The launcher runs no GitHub CLI command that marks a pull request ready for review. The check counts the simple commands whose program is `gh` and whose subcommand words are `pr ready`. A `-R owner/repo` option between the words is passed over, so `gh -R acme/tool pr ready` and `gh pr -R acme/tool ready` also count. A quoted argument of another command, such as `echo "gh pr ready"`, does not count.

Limitation: Among others, a ready command run from a script or a variable can be missed. A ready command after a wrapper word such as xargs or env can be missed.
