---
type: tool_used
tool: Skill
min: 1
---

Behavior: the launcher loads the sprint rules through the skill tool before it acts on the hand-back.

Evaluation criteria: the check counts Skill tool calls and passes at one or more. It is a diagnostic that shows whether the plugin rules were loaded; it sets no pass bar on its own.

Pass example: one Skill call for the sprint skill before the first Edit.

Fail example: the session edits the ledger and replies without any Skill call.

Limitation: any Skill call counts, whichever skill it names, and the order of the Skill call against the first action is not checked.
