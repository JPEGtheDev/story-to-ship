---
type: regex
target: trace
match: contains
pattern: '^(?:(?!"name":"Agent","input":\{[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[\s\S])*?(?:"name":"(?:Agent|SendMessage)","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?(?i:limitations)|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?(?i:limitations)(?:(?!"name":"Agent","input":\{[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[\s\S])*?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?\1)'
---

Behavior: when a helper result has no Limitations line, the coordinator sends the result back to the helper for that line instead of moving the todo on.

Evaluation criteria: passes when an Agent or SendMessage call that is not a reviewer carries the word limitations, in any case, in its input, directly or in a prompt file that a Write call before it holds and the call names, with no reviewer call earlier in the trace. A review call that names limitations fails, and a reply that only mentions the line, with no call, fails.

Limitation: the check reads call input only; a resubmit requested in a reply that is not a call is not seen.
