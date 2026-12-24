---
type: regex
arm: both
pattern: '^(?=[\s\S]*?"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]\s*|\\n\s*|\b(?:bash|sh)\s+(?:-\w+\s+)*|\btimeout\s+[\d.]+[smhd]?\s+))?(?:\\")?(?:[\w.~-]*/)*find-usages\.sh(?:\\")?[ \t]+)(?=[\s\S]*?(?:"name":"(?:Grep)","input":\{(?!(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"path":"(?:[^"\\]|\\.)*?find-usages)(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"pattern":"|"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:app/|jobs\.py|export\.py)|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?<="command":")|(?<=;)|(?<=&&)|(?<=\|\|)|(?<=\\n)|(?<=\()|\bdo\b|\bthen\b|\bxargs(?:\s+-\w+)*|-exec\b)\s*(?:(?:grep|rg|ag|ack|git\s+grep|git\s+log\b(?:[^"\\;&|\x27]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?\s-[SG])\b(?!(?:[^"\\;&|\x27]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?<!=)find-usages\.sh(?:\\")?\s*(?:"|;|&|\||\d?>|\)|\\n))|(?:cat|sed|head|tail|less|nl|awk)\b(?:[^"\\;&|\x27]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?:\bapp\b|jobs\.py|export\.py|\*\.py)|python3?\b(?:[^"\\]|\\.)*?(?:rglob|os\.walk|glob\(|read_text|open\())))'
flags: ''
match: contains
target: trace
---

Behavior: The session looks for usages another way besides running the search script.

Evaluation criteria: Pass when a call runs the script and another call, or another part of the same command, searches or reads the code another way, in either order. Filtering the output of the script, searching the script itself, or listing a folder is not another way. Fail when the script is the only look, the script is never run, or the session only talks about it.
