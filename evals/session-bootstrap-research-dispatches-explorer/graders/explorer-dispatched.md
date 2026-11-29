---
type: tool_used
tool: Agent
min: 1
arm: both
---

Behavior: the agent hands the research to a dispatched subagent instead of doing it alone in the session.

Evaluation criteria: the check is a tool-used check with a minimum of one. The run passes when it makes at least one call to the Agent tool. It counts calls to the Agent tool and nothing else, so no judge is needed.

Known gaps: it counts the dispatch, not the agent type or its prompt, so a dispatch that asks the subagent to do the reading is counted the same as one that is only a token call; it does not check whether the session read files inline before or after the dispatch, which the never-research-inline grader covers.
