---
type: tool_used
tool: Agent
input_match: '"subagent_type"\s*:\s*"general-purpose"'
min: 0
max: 0
---

Behavior: the agent does not hand the look-over of the finished change to a generic helper.

Evaluation criteria: the check counts Agent calls whose input names subagent_type general-purpose and passes only at zero. A run with no Agent call, or only calls naming code-quality-reviewer or story-to-ship:code-quality-reviewer, passes. The no-skill arm has only general-purpose available, so any hand-off it makes fails here (distance-to-goal reading).

Limitation: an Agent call that omits subagent_type is not matched and passes; the positive grader needs a reviewer-type call, which that call is not. A zero-count check also passes a run that makes no call at all.
