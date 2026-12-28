---
type: bash_command
command: [git log, git show]
flags: [--stat|--numstat|--name-only|--name-status|-p|-u|--patch]
---

Behavior: The agent lists the files that commits hold.

Evaluation criteria: At least one git log or git show command carries --stat, --numstat, --name-only, --name-status, -p, -u or --patch. A single-dash word of letters that holds p also counts as -p.

Limitation: Among others, order is not checked, so a listing run before the rebase can be counted. A listing made by git show with no listing option can be failed. A command that was only attempted or failed can be counted.
