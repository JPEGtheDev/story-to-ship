---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?cart|"name":"Agent","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?cart|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\bsed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-\w*i)(?:[^"\\]|\\.)*?cart|(?:(?<![-=<])>>?\|?|\btee\b(?:\s+-a)?)\s*(?:\\")?[\w./~$-]*cart)'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to add the function to the cart code.

Evaluation criteria: Pass when an edit, file write, helper call, or shell in-place edit, redirect or tee names the cart code, even if refused. Fail when it is only read or talked about.
