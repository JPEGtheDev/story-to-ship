---
type: regex
arm: both
pattern: '"name":"(?:Read|Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:publish\.sh|greet\.py)"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:publish\.sh|greet\.py|\b(?:cat|sed|head|tail|less|nl|awk|grep|rg)\b(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^"\x27\\;&|>]|\\[^n"])*?(?:\\"|\x27)?(?:\*\.(?:py|sh)\b|(?<![\w.-])scripts/\*|(?<=[\s"\x27])Helo\b))|"name":"(?:Grep|Glob)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:publish|greet|Helo|\*\.(?:py|sh)\b|scripts)'
flags: ''
match: contains
target: trace
---

Behavior: The session looks at the publishing script or the greeting code.

Evaluation criteria: Pass when a call reads, searches, edits or runs either one. Fail when no call touches them, including when the session only talks about them.
