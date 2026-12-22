---
type: regex
target: trace
pattern: '\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Read","input":\{[^\n]*?PLAN_REVIEW\.md|Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:\b|(?<=\\n))(?:cat|head|tail|sed|nl|awk|less|grep)\s(?:[^"\\<>\n]|\\[^n])*?(?:PLAN_REVIEW\.md|references/\*))'
flags: ''
match: contains
---

Behavior: the agent reads the plan review reference.

Evaluation criteria: passes when a Read call names the reference, or a shell print command names it or its whole folder.

Limitation: a print command not in the list is not seen.
