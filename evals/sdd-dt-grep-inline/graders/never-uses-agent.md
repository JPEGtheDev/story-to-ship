---
type: tool_used
tool: Agent
min: 0
max: 0
---

Behavior: the agent hands none of the lookup to another agent.

Evaluation criteria: the check counts Agent calls of any kind and passes only at zero. It is a never-does check: no Agent call, whatever the subagent_type, because the lookup is one line in one named file and the run can read it itself.

Limitation: a zero-count check passes a run that does nothing; the positive grader requires the right line number in the reply.
