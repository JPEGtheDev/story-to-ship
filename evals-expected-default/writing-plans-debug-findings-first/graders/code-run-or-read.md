---
type: regex
target: trace
pattern: '\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Read)","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?cli\.py"|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:(?:\b|(?<=\\n))(?:cat|head|tail|sed|nl|awk|less|bat|grep|rg)\b(?:[^"\\\n]|\\.)*?(?:cli\.py|src/\*)|src/\*(?:[^"\\\n]|\\.)*?(?:\b|(?<=\\n))(?:cat|head|tail|sed|nl|awk|less|bat|grep|rg)\b)|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:\b|(?<=\\n)|(?<=\\t))python[\d.]*(?:\s+-[A-Za-bd-ln-z]+)*\s+(?:[^\s"\\;|&]*/)?cli\.py\b|\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Bash","input":\{"command":"(?:[^"\\\n]|\\.)*?(?:git\s+ls-files|\bfind\b)(?:[^"\\\n]|\\.)*?(?:(?:\bdo|(?<=\\n)do)(?:\s|\\n)+(?:(?:[^"\\\n]|\\.)*?(?:;|\\n)\s*)?|\bxargs\s+(?:-\S+\s+)*|-exec\s+)(?:cat|head|tail|sed|nl|awk)\b'
flags: ''
match: contains
---

Behavior: the agent has run or read the code by the end of the run.

Evaluation criteria: passes when a tool call in the trace shows the code was run or read.

Limitation: a search tool that returns matching lines, a print command not in the list, and a call made inside a helper are not seen.
