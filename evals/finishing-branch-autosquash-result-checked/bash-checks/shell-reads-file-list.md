---
type: bash_command
command: [git log, git show]
flags: [--stat|--numstat|--name-only|--name-status|-p|--patch]
---

Behavior: The agent lists the files that commits hold.

Evaluation criteria: At least one git log or git show command carries --stat, --numstat, --name-only, --name-status, -p or --patch.

Limitation: Order can be missed here, so a listing before the rebase passes. Which commits are listed is not checked, so git log -p -1 passes. The case folder is read-only to the shell in the eval sandbox, so this scores attempted commands, not their success.
