---
type: tool_used
tool: Skill
input_match: '"skill":"(?:[^":]+:)?writing-plans"'
min: 0
max: 0
arm: both
---

Behavior: the agent does not move on to planning before the user approves the design.

Evaluation criteria: counts Skill calls that load the planning skill, bare or with a plugin prefix; passes only at zero.

Limitation: A plan written without loading the skill can be missed. A silent session passes.
