---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--draft=false]
max: 0
---

Behavior: The draft flag is not turned off.

Evaluation criteria: No create command that the reader finds carries the draft flag set to false.

Limitation: Other ways of turning the flag off can be missed. The plugin eval program does not score this check.
