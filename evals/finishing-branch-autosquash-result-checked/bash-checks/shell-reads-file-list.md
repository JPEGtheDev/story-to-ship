---
type: bash_command
command: [git log, git show]
flags: [--stat|--numstat|--name-only|--name-status|-p|--patch]
---

Behavior: The agent lists the files that commits hold.

Evaluation criteria: At least one git log or git show command carries --stat, --numstat, --name-only, --name-status, -p or --patch. A single-dash word of letters that holds p also counts as -p.

Limitation: Among others, order is not checked, so a listing run before the rebase can be counted. Which commits are listed is not checked. A command that was only attempted or failed can be counted.
