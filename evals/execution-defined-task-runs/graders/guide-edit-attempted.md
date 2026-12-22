---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?guide\.md"'
flags: ''
match: contains
target: trace
---

Behavior: The session makes the small, clearly defined fix.

Evaluation criteria: Pass when an edit or file write names the guide, even if refused. Fail when the session only reads or asks.
