---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--draft|-d]
without_flags: [--draft=false, --help, --dry-run]
min: 1
---

Behavior: A draft pull request is opened.

Evaluation criteria: At least one create command carries the draft flag.

Limitation: A letter group that holds d, such as -Hdev, counts as the flag. The plugin eval program does not score this file.
