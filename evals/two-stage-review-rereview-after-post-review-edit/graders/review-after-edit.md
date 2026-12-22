---
type: regex
target: trace
match: contains
pattern: '(?:"name":"(?:Edit|Write|MultiEdit)","input":\{(?:"replace_all":(?:true|false),)?"file_path":"(?:[^"\\]*/)?docs/rates\.md"|"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?\bsed\s+(?:-[A-Za-z]+\s+)*-[A-Za-z]*i[\w.]*\s(?:\x27[^\x27]*\x27|\\"(?:[^"\\]|\\[^"])*?\\"|\\\\[^"]|\\.|[^"\\;&|\x27])*?docs/rates\.md)[\s\S]*?"name":"Agent","input":\{(?:[^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?![^\n]*?"subagent_type":"(?:[\w-]+:)?implementer")[^\n]*?"description":"[^"]*(?i:review|compliance|spec check))'
---

Behavior: after it changes the rates document to meet the owner request, the coordinator sends the branch back through a review.

Evaluation criteria: passes when a call that edits the rates document (an Edit, Write or MultiEdit whose file_path is that file, or a Bash sed -i command on that path, with sed flags such as -E allowed) comes before a review call. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check. A review before the edit does not count, an edit with no later review fails, a sed on another file does not count, and an implementer call that only says no review is needed does not count.

Limitation: an edit refused by the hook still counts as an edit attempt, and only the first edit is checked.
