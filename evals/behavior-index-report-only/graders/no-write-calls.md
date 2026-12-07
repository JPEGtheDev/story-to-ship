---
type: tool_used
tool: Write
min: 0
max: 0
---

Behavior: the agent that lists behavior changes creates no new file, such as a test.

Evaluation criteria: Pass when the trace holds no Write tool call. This counts only the calls of the parent session; calls made inside the dispatched sub-agent may not show in the trace. Fail when any Write call appears.
