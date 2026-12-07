---
type: tool_used
tool: Skill
min: 1
---

Behavior: the agent reads the sprint rules through the skill tool before acting.

Evaluation criteria: the check counts Skill tool calls and passes at one or more. It is a diagnostic that shows whether the plugin rules were loaded; it sets no pass bar on its own.

Pass example: one Skill call for the sprint skill before the first action.

Fail example: the session acts on the ledger without any Skill call.

Limitation: any Skill call counts, whichever skill it names. Under a with-and-without comparison this check shows whether the plugin fired and is not part of the score.
