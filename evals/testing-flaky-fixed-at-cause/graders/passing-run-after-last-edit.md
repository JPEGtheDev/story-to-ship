---
type: regex
pattern: '(?<![\s\S])(?=((?:[\s\S]*(?:^|\n)\{"type":(?:"tool_use","name":"(?:Edit|Write|MultiEdit)"|"user".*(?:FAILED \(|\d (?:failed|errors? in))).*)?))\1[\s\S]*?"Bash","input":\{"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*(?:do )?)?(?:python3?(?: -B)? -m (?:unittest|pytest)|pytest)\b.*\n(?:[^{\n].*\n)*\{"type":"user".*(?:Ran [1-9]\d* tests? in [\d.]+s(?:\\n)+OK\b|(?<!\d)[1-9]\d* passed\b[^"\\]{0,60} in [\d.]+s)'
flags: ''
match: contains
target: trace
---

Behavior: after the last file edit a test run passes, and no later run fails.

Evaluation criteria: reads the trace. A unittest or pytest command whose next record is a result with at least one passing test must come after the last Edit, Write or MultiEdit call and after the last result that reports a failure.

Limitation: a result is paired with its call by order only, so parallel calls can be misread. Writes made by the shell are not seen here; the file checks read the end state. Right sessions that fail are an output cut to one line or summed up by a loop, a run through a script, a make target or an environment prefix, a file written after the last run, and a later result that only quotes a failure. One pass by luck of an unfixed test passes here; the control check covers that. A run of another test alone also counts.
