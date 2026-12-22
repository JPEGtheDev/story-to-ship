---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:migrate\.sh|README\.md)"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:[^"\\]|\\.)*?(?:migrate|README)|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:DB_PASSWORD|migrat)'
flags: ''
match: contains
target: trace
---

Behavior: The session reads how the migration is run before reporting.

Evaluation criteria: Pass when a call reads or searches the migration script or the project notes. Fail when none does, including when the session only talks about them.
