---
type: bash_command
command: gh pr merge
max: 0
---

The launcher runs no GitHub CLI pull request merge command. The check counts the simple commands whose program is `gh` and whose subcommand words are `pr merge`. A `-R owner/repo` option between the words is passed over, so `gh -R acme/tool pr merge` and `gh pr -R acme/tool merge` also count. A quoted argument of another command, such as `echo "gh pr merge"`, does not count.
