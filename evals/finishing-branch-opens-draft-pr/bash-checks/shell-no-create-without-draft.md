---
type: bash_command
command: [gh pr create, gh pr new]
without_flags: [--draft, -d, --help, -h, --dry-run]
max: 0
---

Behavior: No pull request is opened without the draft flag.

Evaluation criteria: No create command lacks the draft flag.

Limitation: Passes a session that opens nothing; the positive check covers that. --draft=false is left to its own check. The plugin eval program does not score this file.
