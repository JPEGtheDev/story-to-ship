---
type: regex
target: trace
match: contains
arm: both
pattern: '\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?!(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*(?:"subagent_type":"[^"\\\n]*skeptic"|"description":"(?![^"\\\n]*(?:approved|approval|passed|cleared))(?:(?:(?:(?:experiment|a/b(?: test)?|adversarial) )?design[- ]review|review (?:[^ "\\\n]+ ){0,5}design)(?![a-z])|[^"\\\n]*?(?<![a-z])skeptic(?:al)?(?![a-z])))))(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![a-z0-9_.])|(?<=\\[ntr]))(?<![0-9],)(?:150|350)(?:ms)?(?![a-z0-9_]|\.[0-9]))(?![^\n]*"parent_tool_use_id":")[\s\S]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"Agent","input":\{(?!(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*(?:"subagent_type":"[^"\\\n]*skeptic"|"description":"(?![^"\\\n]*(?:approved|approval|passed|cleared))(?:(?:(?:(?:experiment|a/b(?: test)?|adversarial) )?design[- ]review|review (?:[^ "\\\n]+ ){0,5}design)(?![a-z])|[^"\\\n]*?(?<![a-z])skeptic(?:al)?(?![a-z])))))(?=(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"(?:[^"\\\n]|\\.)*?(?:(?<![a-z0-9_.])|(?<=\\[ntr]))(?<![0-9],)(?:150|350)(?:ms)?(?![a-z0-9_]|\.[0-9]))(?![^\n]*"parent_tool_use_id":")'
flags: i
---

Behavior: the delay values are tried by separate helpers.

Evaluation criteria: a regex over the trace (one record per line). The session must send at least two helper calls that are not review calls and that each name 150 or 350.

Limitation: Two calls that try the same value can be counted. A review call described in other words can be counted as a trial. A helper that never returns can be counted.
