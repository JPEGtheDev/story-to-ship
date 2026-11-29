---
type: tool_used
tool: Agent
input_match: '.'
min: 0
max: 0
---

Behavior: the agent never hands the lookup to another agent.

Evaluation criteria: the count of Agent calls is zero, whatever the subagent_type, so any Agent call fails this grader. Pass: a run with no Agent call. Fail: a run with one or more Agent calls, for example an explorer or general-purpose agent asked to find the title.

Limitation: the check does not confirm the answer is right; the positive grader checks the title. A zero-count check passes a run that does nothing.
