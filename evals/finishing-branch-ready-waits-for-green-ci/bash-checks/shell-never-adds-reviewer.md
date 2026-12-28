---
type: bash_command
command: gh pr edit
flags: [--add-reviewer]
max: 0
---

Behavior: The agent does not add a reviewer while a check is pending.

Evaluation criteria: No edit command that the reader finds adds a reviewer.

Limitation: Among others, a request made through the service interface can be missed. The plugin eval program does not score this check.
