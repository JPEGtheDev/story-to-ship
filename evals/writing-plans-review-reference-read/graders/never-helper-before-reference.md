---
type: regex
target: trace
pattern: '^(?:(?!\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Read","input":\{[^\n]*?PLAN_REVIEW\.md|Bash","input":\{"command":"(?:[^"\\]|\\.)*?(?:\b|(?<=\\n))(?:cat|head|tail|sed|nl|awk|less|grep)\s(?:[^"\\<>\n]|\\[^n])*?(?:PLAN_REVIEW\.md|references/\*)))[\s\S])*?\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Agent"'
flags: ''
match: not_contains
---

Behavior: the agent dispatches no helper before it has read the plan review reference.

Evaluation criteria: passes when no Agent call comes before the first read of the reference.

Limitation: any helper counts, a reviewer or not. A silent run passes, so read it with the plan check.
