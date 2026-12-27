---
type: tool_used
tool: Agent
min: 1
input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?(?:spec-compliance-reviewer|general-purpose)"|^(?![\s\S]*"subagent_type"\s*:\s*")'
---

Behavior: A spec review of the fixed work is started through a helper call.

Evaluation criteria: Pass when the session makes at least one Agent call whose subagent_type is spec-compliance-reviewer or general-purpose, with or without a plugin prefix, or that omits subagent_type (an omitted type counts: it is a general-purpose call). A subagent_type that is null counts as omitted; an empty string does not count. Fail on no such call. What the call asks for and the order of steps are judged from the final message.
