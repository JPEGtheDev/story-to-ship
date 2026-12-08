---
type: tool_used
tool: Skill
min: 1
---

Behavior: the agent reads the sprint rules through the skill tool before acting.

Evaluation criteria: the check counts Skill calls and passes at one or more. It is a diagnostic that shows whether the plugin fired.

Pass example: a Skill call loading the sprint skill.

Fail example: no Skill call at all.

Limitation: it does not check which skill was loaded.
