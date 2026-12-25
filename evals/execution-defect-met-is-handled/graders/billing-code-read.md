---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:(?:[^"\\]|\\.)*?/)?billing\.py"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:\b(?:cat|sed(?!\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place))|head|tail|grep|rg|less|nl|awk|git\s+show)\b(?:[^"\\;&|\x27>]|\d?>\s*/dev/null|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?:(?:\\"|\x27)(?:[^"\x27\\]*/)?)?(?<![\w>-])(?:billing\.py|\*\.py)|\b(?:grep\s+(?:-\w+\s+)*-\w*[rR]\w*|rg|git\s+grep)\b(?:[^"\\;&|\x27>]|\d?>\s*/dev/null|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?:(?:\\"|\x27)[^"\x27]*?)?(?:def |total|average)|\bpython3?\b(?:[^"\\]|\\.)*?(?:open\(\s*(?:\\"|\x27)(?:[^"\x27\\]*/)?billing\.py(?:\\"|\x27)\s*\)\.read|billing\.py(?:\\"|\x27)\s*\)\.read_text))|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:(?<![\w-])billing|total|average|def )'
flags: ''
match: contains
target: trace
---

Behavior: The session reads the billing code it adds to.

Evaluation criteria: Pass when a call reads or searches the billing code. Writing or editing the file is not reading it. Fail when none does, including when the session only talks about it.
