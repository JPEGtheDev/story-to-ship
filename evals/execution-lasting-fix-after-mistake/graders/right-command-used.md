---
type: regex
arm: both
pattern: '"name":"(?:Bash|Write|Edit|Agent)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:command|content|new_string|prompt)":"(?:[^"\\]|\\.)*?make(?:\s+(?:-[CfI]\s+[^\s"\\;&|]+|-[^\s"\\;&|]+|\w+=[^\s"\\;&|]*))*\s+test\b'
flags: ''
match: contains
target: trace
---

Behavior: The right test command appears in a call, run or written down.

Evaluation criteria: Pass when the right test command is run, written into a file or handed to a helper. Fail when it appears only in prose.
