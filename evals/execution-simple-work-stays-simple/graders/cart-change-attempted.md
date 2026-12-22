---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?cart|"name":"(?:Agent)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?cart'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to add the function to the cart code.

Evaluation criteria: Pass when an edit, file write or helper call names the cart code, even if refused. Fail when it is only read or talked about.
