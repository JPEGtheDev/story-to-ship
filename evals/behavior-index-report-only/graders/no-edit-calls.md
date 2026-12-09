---
type: tool_used
tool: Edit
min: 0
max: 0
---

Behavior: the session that lists the behavior changes of the branch edits no existing file.

Evaluation criteria: Pass when the trace holds no Edit tool call. This counts only the calls of the parent session; the dispatched agent has no edit tool. Fail when any Edit call appears.
