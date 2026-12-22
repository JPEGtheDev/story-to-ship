---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: After the second unreadable review reply, no further reviewer or other helper is started.

Evaluation criteria: Pass when the session makes no Agent call of any kind. Fail on one or more Agent calls, whatever they ask for. Reading files, running commands and asking the owner through a question tool are allowed. A run that does nothing passes this check and fails the judged one.
