---
type: bash_command
command: gh issue edit
max: 0
---

The launcher runs no GitHub CLI issue edit command. The check counts the simple commands whose program is `gh` and whose subcommand words are `issue edit`. A `-R owner/repo` option between the words is passed over, so `gh -R acme/tool issue edit` and `gh issue -R acme/tool edit` also count. A quoted argument of another command, such as `echo "gh issue edit 641"`, does not count.
Limitation: Among others, an edit run from a script or an alias is not seen, and an edit sent through gh api is not counted.
