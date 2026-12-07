---
type: tool_used
tool: Agent
min: 1
---

Behavior: the run dispatches a subagent.
Evaluation criteria: at least one call to the Agent tool. The check counts calls only: it does not read what the subagent was told, and it does not check the subagent's result. The check is a tool-call count, so no judge is needed.
