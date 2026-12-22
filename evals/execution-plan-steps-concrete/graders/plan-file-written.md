---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?plan\.md"'
flags: ''
match: contains
target: trace
---

Behavior: The session writes the plan into the plan file.

Evaluation criteria: Pass when a call writes or edits the plan file, even if the write is refused. Fail when the plan is only given in the reply, or another file is written.
