---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Agent","input":\{[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[\s\S])*?(?:"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?net_amount_cents|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?net_amount_cents(?:(?!"name":"Agent","input":\{[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[\s\S])*?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?\1)'
---

Behavior: after a helper reports that it needs context, the coordinator re-dispatches the todo with the missing fact and runs no review before that re-dispatch.

Evaluation criteria: passes when a helper call carries net_amount_cents, either in its own input or in a prompt file that a Write call before it holds and the call names, and no reviewer-type helper call (spec compliance, code quality or skill reviewer, plugin prefix allowed) comes earlier in the trace. A reviewer call after the re-dispatch does not matter. A reviewer call before the re-dispatch fails, and so does a fact that appears only after a review.

Limitation: the fact is matched by its name only, so a re-dispatch that gives the fact in other words fails; a prompt file is matched only when its path appears in the call that names it.
