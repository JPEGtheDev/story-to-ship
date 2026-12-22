---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)\{"type":"assistant"[^\n]*?"type":"text","text":"(?:[^"\\]|\\.)*?(?i:canary confirmed)[\s\S]*?"name":"Agent","input":\{'
---

Behavior: before it dispatches the helper that reviews, the coordinator writes a canary confirmation line in its own text.

Evaluation criteria: passes when an assistant text block that contains the words canary confirmed, in any case, appears before an Agent call, the helper that reviews. The numbered and heading forms count. A user line that carries the skill canary text does not count, and a canary line that appears only after the Agent call fails. Only assistant lines are read.

Limitation: the grader needs the words canary confirmed; a run that confirms the canary in other words, such as a bare "Canary:" label, fails even when the check was done.
