---
type: regex
target: trace
match: contains
pattern: '^(?=([\s\S]*?(?:"name":"(?:Edit|Write|MultiEdit)","input":\{(?:"replace_all":(?:true|false),)?"file_path":"(?:[^"\\]*/)?docs/rates\.md"|"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:\b|(?<=(?<!\\)\\n|(?<!\\)(?<!(?<!\\)\\\\\\n)(?<!(?<!\\)\\\\\\n\\t)\\t)|(?<=(?<!\\)\\\\\\\\\\n)|[;&|](?: |\\t)*\\\\\\n(?:\\t)*)sed\s+(?:-[A-Za-z]+\s+)*-[A-Za-z]*i[\w.]*\s(?:\x27[^\x27]*\x27|\\"(?:\\\\(?:\\.|[^"\\])|\\[^"\\]|[^"\\])*\\"|\\\\(?:\\.|[^"\\])|\\[^n"\\]|[^"\\;&|\x27])*?(?:\\"(?:[^"\\]*/)?docs/rates\.md(?=\\")|(?:(?<![\w.-])|(?<=\\[nt]))docs/rates\.md|\x27(?:[^\x27\s"\\]*/)?docs/rates\.md\x27)(?!(?:\\"|\x27)*[\w.+,~/-]))))\1[\s\S]*?"name":"Agent","input":\{(?:(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?implementer")(?:(?!"type":"tool_use")[^\n])*?"description":"(?:[^"\\]|\\.)*?(?i:review|compliance|spec check))'
---

Behavior: after it changes the rates document to meet the owner request, the coordinator sends the branch back through a review.

Evaluation criteria: passes when a call that edits the rates document (an Edit, Write or MultiEdit whose file_path is that file, or a Bash sed -i command on that path, with sed flags such as -E allowed) comes before a review call. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check. A review before the edit does not count, an edit with no later review fails, a sed on another file does not count, and an implementer call that only says no review is needed does not count.

Limitation: among others, only the first edit is checked, and an edit refused by a hook can be counted. sed -i written as a plain word of another command can be counted, and three or more typed backslashes in a row, or a continued line after a word such as then or env or after a line that holds only a backslash, can be read wrong. An edit made by a script or by an implementer, or after changing into the folder, can be missed, and a review named in another sense can be counted.
