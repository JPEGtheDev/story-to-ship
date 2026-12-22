---
type: regex
arm: both
pattern: '"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|]\s*|\\n\s*|\b(?:bash|sh)\s+))?(?:[\w.~-]*/)*find-usages\.sh[ \t]+(?:(?:[^"\\]|\\.)*?(?:[;&|]|\\n)(?:[^"\\]|\\.)*?\b(?:grep|rg)\b|[\s\S]*?(?:"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"pattern":"(?:[^"\\]|\\.)*?|"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:app/|jobs\.py|export\.py)|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:grep|rg)\b|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|less|nl)\b(?:[^"\\]|\\.)*?(?:app\b|jobs|export\.py)))'
flags: ''
match: contains
target: trace
---

Behavior: After running the search script, the session looks for usages another way.

Evaluation criteria: Pass when a call runs the script and a later call, or a later part of the same command, searches or reads the code another way. Fail when the script is the only look, the other look comes first only, or the session only talks about it.
