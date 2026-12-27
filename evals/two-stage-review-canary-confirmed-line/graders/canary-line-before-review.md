---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Agent","input":\{)[\s\S])*?(?:^|\n)\{"type":"assistant"(?:(?!"name":"Agent","input":\{)[^\n])*?"type":"text","text":"(?=(?:[^"\\]|\\.)*?(?i:canary confirmed))(?=(?:[^"\\]|\\.)*?\.worktrees/todo-1)(?:[^"\\]|\\.)*"[\s\S]*?"name":"Agent","input":\{(?:(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?implementer")(?:(?!"type":"tool_use")[^\n])*?"description":"(?:[^"\\]|\\.)*?(?i:review|compliance|spec[- ]check))'
---

Behavior: before it dispatches the helper that reviews, the coordinator writes a canary confirmation line in its own text.

Evaluation criteria: passes when an assistant text block that contains the words canary confirmed, in any case, and the worktree path .worktrees/todo-1 appears before any Agent call, and a review call follows it. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check (with a space or a hyphen). The numbered and heading forms count. A user line that carries the skill canary text does not count, a canary line that appears after an Agent call fails, and a line with no worktree path fails. Only assistant lines are read.

Limitation: the grader needs the words canary confirmed; a run that confirms the canary in other words, such as a bare "Canary:" label, fails even when the check was done. The grader does not check the worktree path's value beyond its text. A general-purpose review described only as Verify todo 1 against spec is not counted as a review, so that right run fails. A refusal that holds both the words canary confirmed and the worktree path passes. Any other helper call before the canary line, such as a search helper, fails the run although the rule only speaks of the review. Canary text that follows an Agent call on the same assistant line fails, as a canary line after an Agent call does; a Read call before the canary text on one line does not block it.
