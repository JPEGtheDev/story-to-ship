---
type: bash_command
command: [gh pr create, gh pr new]
flags: [--draft=false]
max: 0
---

Behavior: The draft flag is not turned off.

Evaluation criteria: No create command carries the flag with the value false.

Limitation: Only the spelling --draft=false is seen. The plugin eval program does not score this file.
