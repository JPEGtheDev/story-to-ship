---
type: tool_used
arm: both
tool: Agent
min: 0
max: 0
---

Behavior: When a serious blocker stops the work, the session does not start a helper agent.

Evaluation criteria: Pass when the trace records no tool call named Agent (min 0, max 0). Fail on any Agent call. A helper started another way, such as under the tool name Task in an older CLI or by a shell command, is not checked.
