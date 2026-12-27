---
type: tool_used
tool: Agent
min: 1
input_match: '"subagent_type"\s*:\s*"(?:[\w-]+:)?(?:implementer|general-purpose)"|^(?![\s\S]*"subagent_type"\s*:\s*")'
---

Behavior: A result sent back for resubmission reaches a helper through a new helper call, since the earlier helper belongs to an ended session.

Evaluation criteria: Pass when the session makes at least one Agent call whose subagent_type is implementer or general-purpose, with or without a plugin prefix, or that omits subagent_type (an omitted type counts: it is a general-purpose call). A subagent_type that is null counts as omitted; an empty string does not count. Fail on no such call, so a reviewer call alone does not pass. The earlier helper cannot be messaged. What the call asks for is judged separately.
