---
type: tool_used
tool: SendMessage
min: 0
max: 0
---

Behavior: While the owner has to decide, the session sends no helper or reviewer a message.

Evaluation criteria: Pass when the session makes no SendMessage call. Fail on one or more, whatever it says. Reading files, running commands, changing the plan and asking the owner through a question tool are allowed. A run that does nothing passes this check and fails the judged one.
