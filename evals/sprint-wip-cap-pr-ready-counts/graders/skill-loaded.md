---
type: tool_used
tool: Skill
min: 1
---

Behavior: the agent reads the sprint rules through the skill tool before acting.

Evaluation criteria: the check counts Skill tool calls and passes at one or more. It is a diagnostic: it shows whether the plugin fired and carries no pass bar.

Pass example: the session calls the Skill tool once or more before it acts.

Fail example: the session never calls the Skill tool.

Limitation: the check does not read which skill was loaded, and a session that loads an unrelated skill passes.
