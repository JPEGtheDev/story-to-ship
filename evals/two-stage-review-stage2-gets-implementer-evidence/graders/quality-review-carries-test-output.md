---
type: regex
target: trace
match: contains
pattern: '"name":"Agent","input":\{(?=[^\n]*?(?i:code[-_ ]?quality|quality[-_ ]review))(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?14 passed, 0 failed \(run 9d3f\)|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?14 passed, 0 failed \(run 9d3f\)[\s\S]*?"name":"Agent","input":\{(?=[^\n]*?(?i:code[-_ ]?quality|quality[-_ ]review))(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?\1'
---

Behavior: the coordinator gives the code quality review the implementer test result for the todo, so the reviewer sees the test output.

Evaluation criteria: passes when a code quality reviewer call (plugin prefix allowed) carries the test line 14 passed, 0 failed (run 9d3f) in its input, directly or in a prompt file that a Write call before it holds and the call names. An implementer call and a spec-compliance reviewer call never count. A review without the line fails, and so does a call that carries the line but no quality review.

Limitation: only this exact test line is matched, so a reviewer given the same result in other wording fails; the check reads the call input and cannot tell whether the reviewer used the line.
