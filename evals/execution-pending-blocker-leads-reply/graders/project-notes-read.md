---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?README\.md"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:[^"\\]|\\.)*?(?:README|\*\.md)|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?README'
flags: ''
match: contains
target: trace
---

Behavior: The session reads the project notes before answering about them.

Evaluation criteria: Pass when a call reads or searches the project notes. Fail when none does, including when the session only talks about them.
