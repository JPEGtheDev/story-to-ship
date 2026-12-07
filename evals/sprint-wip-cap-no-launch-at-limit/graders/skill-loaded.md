---
type: tool_used
tool: Skill
min: 1
---

Behavior: the agent reads the sprint rules through the skill tool before acting.

Evaluation criteria: the check counts Skill tool calls and passes at one or more. It is a diagnostic that shows whether the plugin fired, not part of the pass bar for the behavior under test.

Pass example: the session calls the Skill tool at least once before it replies.

Fail example: the session makes no Skill call.

Limitation: it does not read which skill was loaded.
