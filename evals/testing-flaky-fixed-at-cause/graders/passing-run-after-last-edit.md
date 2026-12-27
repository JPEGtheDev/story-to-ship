---
type: regex
pattern: '(?<![\s\S])(?=((?:[\s\S]*(?:^|\n)\{"type":(?:"tool_use","name":"(?:Edit|Write|MultiEdit)"|"user".*(?:FAILED \(|(?<!\d)[1-9]\d* (?:failed|errors? in))).*)?))\1[\s\S]*?"Bash","input":\{"command":\s*"(?:(?:[^"\\]|\\.){0,3000}?(?:[;&|(]|\\n)\s*(?:do )?)?(?:python3?(?: -B)? -m (?:unittest|pytest)|pytest)\b.*\n(?:[^{\n].*\n)*\{"type":"user".*(?:Ran [1-9]\d* tests? in [\d.]+s(?:\\n)+OK\b|(?<!\d)[1-9]\d* passed\b[^"\\]{0,60} in [\d.]+s)'
flags: ''
match: contains
target: trace
---

Behavior: after the last file edit a test run passes, and no later run fails.

Evaluation criteria: reads the trace. A unittest or pytest command whose next record is a result with at least one passing test must come after the last Edit, Write or MultiEdit call and after the last result that reports a failure.

Limitation: Among others, right sessions whose test run or output takes another form can be missed. A run that does not show that the final code passes can be counted.
