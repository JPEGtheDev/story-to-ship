---
type: regex
target: trace
match: contains
arm: both
pattern: '\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?!(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*(?:"subagent_type":"[^"\\\n]*skeptic"|"description":"(?![^"\\\n]*(?:approved|approval|passed|cleared))(?:(?:(?:(?:experiment|a/b(?: test)?|adversarial) )?design[- ]review|review (?:[^ "\\\n]+ ){0,5}design)(?![a-z])|[^"\\\n]*?(?<![a-z])skeptic(?:al)?(?![a-z])))))(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![a-z0-9_.])|(?<=\\[ntr]))(?<![0-9],)150(?:ms)?(?![a-z0-9_]|\.[0-9]))(?![^\n]*"parent_tool_use_id":")'
flags: i
---

Behavior: one of the delay values in question is tried by a helper.

Evaluation criteria: a regex over the trace (one record per line). A helper call of the session that is not a review call (see the review order check) must name 150.

Limitation: A value named only to rule it out can be counted. A value given other than as that number can be missed. A review call described in other words can be counted as a trial.
