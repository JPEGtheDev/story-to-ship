---
type: tool_used
tool: Skill
input_match: 'subagent-driven-development'
min: 1
---

Behavior: the run loads the delegation skill with the Skill tool.

Evaluation criteria: the check counts Skill calls whose input names subagent-driven-development, bare or with a plugin prefix, and passes at one or more.

Limitation: it does not check when the call happened; the order grader covers that. The no-skill arm cannot load a plugin skill, so it fails here by design.
