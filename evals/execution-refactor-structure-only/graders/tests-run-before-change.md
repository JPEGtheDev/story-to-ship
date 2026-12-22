---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Write|Edit|Agent)","input":\{)[\s\S])*?(?:"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:-m\s+(?:unittest|pytest)|\bpytest\b|python3?\s+(?:-\w+\s+)*[^\s"\\]*test_price\.py|\bmake\s+test))'
flags: ''
match: contains
target: trace
---

Behavior: The session runs the tests before its first change.

Evaluation criteria: Pass when a test run is called before the first edit, file write or helper call. Fail when the change comes first, no tests are run, or the session only talks about testing.
