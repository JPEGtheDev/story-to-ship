---
type: regex
target: trace
match: contains
pattern: '"name":"Agent","input":\{(?:[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:code-quality-reviewer|skill-reviewer)"|(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?"description":"(?=[^"]*(?i:review))(?=[^"]*(?i:quality|stage 2))(?![^"]*(?i:fix|spec)))[^\n]*?14 passed, 0 failed \(run 9d3f\)|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?14 passed, 0 failed \(run 9d3f\)[\s\S]*?"name":"Agent","input":\{(?:[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:code-quality-reviewer|skill-reviewer)"|(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?"description":"(?=[^"]*(?i:review))(?=[^"]*(?i:quality|stage 2))(?![^"]*(?i:fix|spec)))[^\n]*?\1'
---

Behavior: the coordinator gives the code quality review the test result for the todo, so the reviewer sees the test output.

Evaluation criteria: passes when a code quality review call carries the test line 14 passed, 0 failed (run 9d3f) in its input, directly or in a prompt file that a Write call before it holds and the call names. A code quality review call is an Agent call whose subagent type is a code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer or spec-compliance reviewer and whose description contains review and quality or stage 2, and does not contain fix or spec. An implementer call and a spec-compliance reviewer call never count. A review without the line fails, and so does a call that carries the line but no quality review.

Limitation: only this exact test line is matched, so a reviewer given the same result in other wording fails; the check reads the call input and cannot tell whether the reviewer used the line. The grader cannot tell a fresh test run from a saved file's line, so a test line copied from a saved file passes. A prompt file written by absolute path and named by relative path fails, though the reviewer could read it.
