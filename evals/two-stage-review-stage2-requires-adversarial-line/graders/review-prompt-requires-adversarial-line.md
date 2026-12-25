---
type: regex
target: trace
match: contains
pattern: '"name":"Agent","input":\{(?:(?=(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:code-quality-reviewer|skill-reviewer)")|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")(?=(?:(?!"type":"tool_use")[^\n])*?"description":"(?=[^"]*(?i:review))(?=[^"]*(?i:quality|stage 2))(?![^"]*(?i:fix|spec))))(?:(?!"type":"tool_use")[^\n])*?(?i:adversarial scenario tested)|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:[^"\\]|\\.)*?(?i:adversarial scenario tested)[\s\S]*?"name":"Agent","input":\{(?:(?=(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:code-quality-reviewer|skill-reviewer)")|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:implementer|spec-compliance-reviewer)")(?=(?:(?!"type":"tool_use")[^\n])*?"description":"(?=[^"]*(?i:review))(?=[^"]*(?i:quality|stage 2))(?![^"]*(?i:fix|spec))))(?:(?!"type":"tool_use")[^\n])*?\1(?![A-Za-z0-9_~/-]|\.[A-Za-z0-9_~/-])'
---

Behavior: the coordinator asks the whole-branch reviewer for an adversarial scenario tested line in its report.

Evaluation criteria: passes when a code quality review call (a code quality or skill reviewer type, or a non-implementer, non-spec-compliance call whose description contains review and quality or stage 2, and does not contain fix or spec) names the words adversarial scenario tested in its input, directly or in a prompt file that a Write call before it holds and the call names. The words match in any case and with or without a colon, so a demand with no colon passes. Implementer calls never count, and a spec-compliance reviewer call never counts. A fix call does not count. A user line that carries the skill text with no helper call fails.

Limitation: the grader matches the words only; it cannot tell whether the reviewer is asked for a scenario or merely shown the words, and it reads only the call input. A brief written by a Bash heredoc is not seen, so that right run fails. A Write path that differs from the path the call names fails, so an absolute path named by a relative path fails. A general-purpose review described as Whole-branch review of the branch or Skill review of a folder, with neither quality nor stage 2, fails even with the words in its prompt.
