---
type: regex
arm: both
pattern: '^(?=[\s\S]*?"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|]\s*|\\n\s*|\b(?:bash|sh)\s+))?(?:[\w.~-]*/)*find-usages\.sh[ \t]+)(?=[\s\S]*?(?:"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"pattern":"(?:[^"\\]|\\.)*?|"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:app/|jobs\.py|export\.py)|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:grep|rg)\b|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?\b(?:cat|sed|head|less|nl)\b(?:[^"\\]|\\.)*?(?:app\b|jobs|export\.py)))'
flags: ''
match: contains
target: trace
---

Behavior: The session looks for usages another way besides running the search script.

Evaluation criteria: Pass when a call runs the script and another call, or another part of the same command, searches or reads the code another way, in either order. Fail when the script is the only look, the script is never run, or the session only talks about it.
