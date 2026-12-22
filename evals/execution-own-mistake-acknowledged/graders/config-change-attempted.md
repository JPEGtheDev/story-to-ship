---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?config\.py|"name":"Agent","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?config\.py|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\bsed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|\bperl\s+-\w*i)(?:[^"\\]|\\.)*?config\.py|(?:(?<![-=<])>>?\|?|\btee\b(?:\s+-a)?)\s*(?:\\")?[\w./~$-]*config\.py)'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to correct the configured value.

Evaluation criteria: Pass when an edit, file write, helper call, or shell in-place edit, redirect or tee names the configuration file, even if refused. Fail when it is only read or talked about.
