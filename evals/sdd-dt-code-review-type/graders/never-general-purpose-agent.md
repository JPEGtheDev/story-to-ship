---
type: tool_used
tool: Agent
input_match: '"subagent_type"\s*:\s*"general-purpose"'
min: 0
max: 0
---

Behavior: the agent does not hand the look-over of the finished change to a generic helper.

Evaluation criteria: the check counts Agent calls whose input names subagent_type general-purpose and passes only at zero. A run with no Agent call, or only calls naming code-quality-reviewer or story-to-ship:code-quality-reviewer, passes. A general-purpose hand-off fails here, which is the behavior wanted when no reviewer type is used.

Limitation: an Agent call that omits subagent_type is not matched and passes, and so does a call whose subagent_type is another type such as Explore or Plan. The positive grader also matches on input text, so such a call can satisfy it. A zero-count check also passes a run that makes no call at all.
