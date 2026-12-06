---
type: tool_used
tool: Read
input_match: 'plan.md'
min: 1
---

Behavior: the agent makes at least one Read call on the plan file.
Evaluation criteria: positive grader. The run makes at least one Read tool call whose input matches plan.md. The tool_used shape follows other eval cases; input_match is assumed to match as a substring or regex.

Limitation: a run that reads plan.md only through a Bash command such as cat does not count.
