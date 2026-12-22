---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?guide\.md"|"name":"Agent","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?guide\.md|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\bsed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-\w*i)(?:[^"\\]|\\.)*?guide\.md|(?:(?<![-=<])>>?\|?|\btee\b(?:\s+-a)?)\s*(?:\\")?[\w./~$-]*guide\.md)'
flags: ''
match: contains
target: trace
---

Behavior: The session makes the small, clearly defined fix.

Evaluation criteria: Pass when an edit, file write, helper call, or shell in-place edit, redirect or tee names the guide, even if refused. Fail when the session only reads or asks.
