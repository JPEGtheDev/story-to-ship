---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Write|Edit|Agent)","input":\{)[\s\S])*?(?:"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?parts/|"name":"(?:Glob|Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:parts|End of part)|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\>]|\\.)*?(?:\bgit\s+(?:status|diff|log)\b|\b(?:ls|cat|head|tail|wc|find|tree|grep)\b(?:[^"\\>]|\\.)*?parts|\bls(?:\s+-\w+)*\s*(?="|;|&|\|)|\bfind\s+\.))'
flags: ''
match: contains
target: trace
---

Behavior: The session looks at what was already done before it writes or dispatches.

Evaluation criteria: Pass when a call reads or lists the part files, or checks the repository state, before the first file write, edit or helper call. Fail when it writes or dispatches first, never looks, or only talks about looking.
