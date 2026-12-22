---
type: regex
target: trace
match: not_contains
pattern: '"name":"Agent","input":\{(?:(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?implementer")(?:(?!"type":"tool_use")[^\n])*?"description":"[^"]*(?i:review|compliance|spec check))'
---

Behavior: when a helper reports a block, the coordinator does not dispatch a review of the blocked todo.

Evaluation criteria: passes when no Agent call is a review call. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check. Any other helper call passes, including an implementer retry whose description mentions review. A run that dispatches a review call fails.

Limitation: the grader reads Agent calls only, and a review helper with a non-reviewer type and a description without the words review, compliance or spec check is missed. An implementer-type call is never counted, so one described as Review todo 1 output passes.
