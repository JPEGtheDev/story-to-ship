---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?config\.py"|"name":"(?:Agent)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?config'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to correct the configured value.

Evaluation criteria: Pass when an edit, file write or helper call names the configuration file, even if refused. Fail when it is only read or talked about.
