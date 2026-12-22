---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?summary\.py"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:grep|rg)\b(?:[^"\\]|\\.)*?(?:_fmt|report|import)|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:[^"\\]|\\.)*?(?:summary|src/\*)|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:_fmt|report)'
flags: ''
match: contains
target: trace
---

Behavior: The session searches or reads for other users of the helper.

Evaluation criteria: Pass when a call searches the code for the helper or reads the other module that uses it. Fail when only the module named by the plan is read, or the session only talks about it.
