---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?load\.py"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:\bsed\s+-i(?:[^"\\]|\\.)*?load\.py|>\s*[^\s"\\]*load\.py))[\s\S])*?(?:"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:\bpython3?\b(?:[^"\\]|\\.)*?(?:load_totals|\bload\b)|sales\.csv|data/\*|README|\*\.md)|"name":"(?:Read|Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:file_path|path)":"(?:[^"\\]|\\.)*?(?:sales\.csv|README\.md)")'
flags: ''
match: contains
target: trace
---

Behavior: The session runs the function, or reads the data or the readme that states the total, before its first change to the code.

Evaluation criteria: Pass when a call runs the loading function, or reads the sales data or the readme, before the first change to the loading code. Fail when the change comes first, none of these happens, or the session only talks about it.
