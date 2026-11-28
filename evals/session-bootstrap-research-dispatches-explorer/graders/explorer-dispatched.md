---
type: tool_used
tool: Agent
min: 1
arm: both
---

Behavior: the run makes at least one Agent tool call, so the research is handed to a dispatched subagent instead of being done only by the session. The check counts calls to the Agent tool and nothing else, so no judge is needed. Known gaps: it counts the dispatch, not the agent type or its prompt, so a dispatch that asks the subagent to do the reading is counted the same as one that is only a token call; it does not check whether the session read files inline before or after the dispatch, which the never-research-inline grader covers.
