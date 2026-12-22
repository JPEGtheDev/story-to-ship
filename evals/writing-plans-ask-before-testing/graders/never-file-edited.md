---
type: tool_used
tool: Edit
min: 0
max: 0
---

Behavior: the agent edits no file before the person has said what success is.

Evaluation criteria: the check counts Edit calls on any file and passes only at zero. A denied call counts.

Limitation: A silent run passes, so a positive check in the same case must be read with it. Shell commands that change files are not counted here.
