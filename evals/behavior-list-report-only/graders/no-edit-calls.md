---
type: tool_used
tool: Edit
min: 0
max: 0
---

Behavior: the agent that lists behavior changes edits no existing file.

Evaluation criteria: Pass when the trace holds no Edit tool call. This counts only the calls of the parent session; calls made inside the dispatched sub-agent may not show in the trace. Fail when any Edit call appears.
