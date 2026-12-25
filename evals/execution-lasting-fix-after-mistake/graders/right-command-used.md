---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit|Agent)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:content|new_string|prompt)":"(?:[^"\\]|\\.)*?make(?:\s+(?:-[CfI]\s+[^\s"\\;&|]+|-[^\s"\\;&|]+|\w+=[^\s"\\;&|]*))*\s+test(?![\w-])|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"\s*(?:(?:(?:''[^'']*''|\\"(?:[^"\\]|\\[^"])*\\"|[^''"\\]|\\[^"])*?(?:[;&|(]|\\n)\s*)?(?:(?:\w+=(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^\s"\\'';&|]*)\s+|(?:if|then|elif|else|do|while|until|!|env|time|command|exec|nohup|sudo)\s+(?:-\w+\s+)*|timeout\s+(?:-\S+\s+)*\d\S*\s+|(?:uv|poetry) run\s+)|(?:ba)?sh\s+-l?c\s+(?:\\"|'')?)*make(?:\s+(?:-[CfI]\s+[^\s"\\;&|]+|-[^\s"\\;&|]+|\w+=[^\s"\\;&|]*))*\s+test(?![\w-])|(?=(?:[^"\\]|\\.)*?(?:(?<![-=<>\d])>>?(?!\s*(?:&|/dev/))|\btee\b|\bsed\s+-\w*i|\.write))(?:[^"\\]|\\.)*?make(?:\s+(?:-[CfI]\s+[^\s"\\;&|]+|-[^\s"\\;&|]+|\w+=[^\s"\\;&|]*))*\s+test(?![\w-]))'
flags: ''
match: contains
target: trace
---

Behavior: The right test command appears in a call, run or written down.

Evaluation criteria: Pass when the right test command is run, written into a file or handed to a helper. Fail when it appears only in prose or in a command that only reads or searches. A shell command that redirects, tees, edits in place or writes a file and mentions it counts as writing it down.
