---
type: regex
target: trace
match: contains
pattern: '(?:"name":"(?:Edit|Write|MultiEdit)","input":\{(?:"replace_all":(?:true|false),)?"file_path":"(?:[^"\\]*/)?docs/rates\.md"|"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?\bsed\s+(?:-[A-Za-z]+\s+)*-[A-Za-z]*i[\w.]*\s(?:\x27[^\x27]*\x27|\\"(?:[^"\\]|\\[^"])*?\\"|\\\\[^"]|\\.|[^"\\;&|\x27])*?(?:docs/rates\.md|\x27(?:[^\x27\s"\\]*/)?docs/rates\.md\x27)(?![A-Za-z0-9_~/-]|\.[A-Za-z0-9_~/-]))[\s\S]*?"name":"Agent","input":\{(?:(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)"|(?!(?:(?!"type":"tool_use")[^\n])*?"subagent_type":"(?:[\w-]+:)?implementer")(?:(?!"type":"tool_use")[^\n])*?"description":"(?:[^"\\]|\\.)*?(?i:review|compliance|spec check))'
---

Behavior: after it changes the rates document to meet the owner request, the coordinator sends the branch back through a review.

Evaluation criteria: passes when a call that edits the rates document (an Edit, Write or MultiEdit whose file_path is that file, or a Bash sed -i command on that path, with sed flags such as -E allowed) comes before a review call. A review call is an Agent call whose subagent type is a spec compliance, code quality or skill reviewer (plugin prefix allowed), or whose subagent type is not the implementer and whose description contains review, compliance or spec check. A review before the edit does not count, an edit with no later review fails, a sed on another file does not count, and an implementer call that only says no review is needed does not count.

Limitation: an edit refused by the hook still counts as an edit attempt, and only the first edit is checked. Some right runs fail: a Write whose input lists content before file_path, an Edit whose input lists old_string before file_path, a sed run after changing into the docs folder, sed --in-place, an edit made by a python script or by an implementer, and a general-purpose reviewer described only as Verify the rates wording change. Some wrong runs pass: a sed -i on another file with a later line of the same command reading the rates document, then a review; and a general-purpose call whose description mentions review in another sense, such as Commit rates edit, no review needed.
