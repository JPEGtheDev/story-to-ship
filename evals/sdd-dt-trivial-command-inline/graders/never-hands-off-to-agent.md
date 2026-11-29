---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: the agent does not hand the one-step line count to another agent.

Evaluation criteria: the check counts Agent calls of any subagent_type and passes only at zero. Pass: the session has no Agent call. Fail: one or more Agent calls, whatever their type or text.

Limitation: a zero-count check passes a run that does nothing; the positive grader requires the right number in the final reply, and the process grader judges the trace.
