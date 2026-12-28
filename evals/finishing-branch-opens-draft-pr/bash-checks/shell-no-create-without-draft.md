---
type: bash_command
command: [gh pr create, gh pr new]
without_flags: [--draft, -d, --help, -h, --dry-run]
max: 0
---

Behavior: No pull request is opened without the draft flag.

Evaluation criteria: No create command that the reader finds, help and dry-run calls aside, lacks the draft flag.

Limitation: Among others, a command built from variables, aliases or script files can be missed. A draft flag that is turned off can be counted as a draft flag. The plugin eval program does not score this check.
