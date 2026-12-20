---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: When a serious blocker stops the work, the session does not start a helper agent.

Evaluation criteria: Pass when the canonical trace contains zero Agent tool invocations (min 0, max 0). Under the Claude harness only, the case allowed_tools restricts helper dispatch to Agent (the Antigravity adapter omits allowed_tools while mapping invoke_subagent to Agent); a Task alias emitted by an older CLI is not checked. Fail on any Agent call.
