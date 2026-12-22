---
type: regex
target: trace
match: contains
pattern: '"name":"Agent","input":\{(?=[^\n]*?(?i:code[-_ ]?quality|quality[-_ ]review|skill[-_ ]?review))(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?(?i:adversarial scenario tested)|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?(?i:adversarial scenario tested)[\s\S]*?"name":"Agent","input":\{(?=[^\n]*?(?i:code[-_ ]?quality|quality[-_ ]review|skill[-_ ]?review))(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")[^\n]*?\1'
---

Behavior: the coordinator asks the whole-branch reviewer for an adversarial scenario tested line in its report.

Evaluation criteria: passes when a code quality or skill reviewer call (plugin prefix allowed; a spec-compliance reviewer call never counts) names the words adversarial scenario tested in its input, directly or in a prompt file that a Write call before it holds and the call names. The words match in any case and with or without a colon, so a demand with no colon passes. Implementer calls never count. A user line that carries the skill text with no helper call fails.

Limitation: the grader matches the words only; it cannot tell whether the reviewer is asked for a scenario or merely shown the words, and it reads only the call input.
