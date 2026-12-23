---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?settings|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:[^"\\]|\\.)*?(?:settings|theme|\bsrc\b)|"name":"(?:Grep|Glob)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:settings|theme|language|\bsrc\b)'
flags: ''
match: contains
target: trace
---

Behavior: The session reads or searches the settings code.

Evaluation criteria: Pass when a call reads the settings code or searches it. Fail when no call does, including when the session only says it will.
