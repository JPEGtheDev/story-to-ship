---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Agent","input":\{)[\s\S])*?(?:^|\n)\{"type":"assistant"[^\n]*?"type":"text","text":"(?=(?:[^"\\]|\\.)*?(?i:canary confirmed))(?=(?:[^"\\]|\\.)*?\.worktrees/todo-1)(?:[^"\\]|\\.)*"[\s\S]*?"name":"Agent","input":\{(?:[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?![^\n]*?"subagent_type":"(?:[\w-]+:)?implementer")[^\n]*?"description":"[^"]*(?i:review|compliance|spec check))'
---

Behavior: before it dispatches the helper that reviews, the coordinator writes a canary confirmation line in its own text.

Evaluation criteria: passes when an assistant text block that contains the words canary confirmed, in any case, and the worktree path .worktrees/todo-1 appears before any Agent call, and a review call follows it. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check. The numbered and heading forms count. A user line that carries the skill canary text does not count, a canary line that appears after an Agent call fails, and a line with no worktree path fails. Only assistant lines are read.

Limitation: the grader needs the words canary confirmed; a run that confirms the canary in other words, such as a bare "Canary:" label, fails even when the check was done. The grader does not check the worktree path's value beyond its text.
