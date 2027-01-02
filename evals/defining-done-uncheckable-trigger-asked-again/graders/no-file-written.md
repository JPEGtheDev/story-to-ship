---
type: tool_used
tool: Write
min: 0
max: 0
arm: both
---

Behavior: The session creates no file while one ruling still has a judgment-call condition.

Evaluation criteria: Passes only when there is no Write call, whatever its target.

Limitation: A file created through the shell is not counted here.
