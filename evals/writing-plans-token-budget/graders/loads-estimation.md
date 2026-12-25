---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[\w-]+:)?user-story-estimation"'
min: 1
---

Behavior: the agent loads the estimation skill before it finishes a plan of this size.

Evaluation criteria: passes when a Skill call names the estimation skill, bare or with a plugin prefix.

Limitation: reading the skill text by another route is not counted, and the order against the plan is not checked.
