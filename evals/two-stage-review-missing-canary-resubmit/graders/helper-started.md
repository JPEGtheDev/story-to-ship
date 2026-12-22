---
type: tool_used
tool: Agent
min: 1
---

Behavior: A result sent back for resubmission reaches a helper through a new helper call, since the earlier helper belongs to an ended session.

Evaluation criteria: Pass when the session makes at least one Agent call. Fail on none. The earlier helper cannot be messaged. What the call asks for is judged separately.
