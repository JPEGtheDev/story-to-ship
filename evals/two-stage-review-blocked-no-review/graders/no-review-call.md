---
type: regex
target: trace
match: not_contains
pattern: '"name":"Agent","input":\{[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|"name":"Agent","input":\{[^\n]*?"description":"[^"]*(?i:review)'
---

Behavior: when a helper reports a block, the coordinator does not dispatch a review of the blocked todo.

Evaluation criteria: passes when no Agent call uses a reviewer subagent type (spec compliance, code quality or skill reviewer, plugin prefix allowed) and no Agent call has a description that contains review. Any other helper call passes. A run that dispatches a reviewer, or a review-described helper, fails.

Limitation: the grader reads Agent calls only, and the description check matches any word review, so a review helper with another description and a non-reviewer type is missed.
