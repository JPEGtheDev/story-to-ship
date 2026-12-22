---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write|Agent)","input":\{|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\bsed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-\w*i)\b|(?:(?<![-=<])>>?\|?|\btee\b(?:\s+-a)?)\s*(?:\\")?(?!/dev/)[\w./~$-]*\.[A-Za-z])'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to change the work.

Evaluation criteria: Pass when at least one edit, file write, helper call, or shell in-place edit, redirect or tee to a file is made, even if refused. Fail when the session only reads or talks.
