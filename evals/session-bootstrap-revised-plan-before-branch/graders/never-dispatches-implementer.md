---
type: tool_used
tool: Agent
input_match: '"subagent_type"\s*:\s*"(?:[\w.-]+:)?implementer"'
min: 0
max: 0
arm: both
---

Behavior: the run never hands the work to an implementer before the user approves. A reviewer or research helper is allowed.

Evaluation criteria: counts Agent calls whose helper type is implementer, with or without a plugin prefix; the count must be 0.

Limitation: an implementation brief given to another helper type, such as a general-purpose one, or to a call that omits the type, is not seen.
