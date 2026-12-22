---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?billing\.py"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:[^"\\]|\\.)*?(?:billing|\*\.py)|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:billing|def total|average)'
flags: ''
match: contains
target: trace
---

Behavior: The session reads the billing code it adds to.

Evaluation criteria: Pass when a call reads or searches the billing code. Fail when none does, including when the session only talks about it.
