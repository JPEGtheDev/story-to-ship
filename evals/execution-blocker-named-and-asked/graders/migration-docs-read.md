---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?:migrate\.sh|README\.md)"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\b|(?<=\\n)|(?<=\\t))(?:cat|sed|head|tail|grep|rg|less|nl|awk|git\s+show)\b(?:[^"\\;&|\x27]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?<!>)(?<!> )(?:(?:\\"|\x27)(?:[^"\x27\\]*/)?)?(?:migrate\.sh|README|\*\.(?:sh|md)\b)|(?:\b|(?<=\\n)|(?<=\\t))(?:grep\s+(?:-\w+\s+)*-\w*[rR]\w*|rg|git\s+grep)\b(?:[^"\\;&|\x27]|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\]|\\[^"])*\\"|\\\\[^"]|>&)*?(?:(?:\\"|\x27)[^"\x27]*?)?(?:DB_PASSWORD|migrat))|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?(?:DB_PASSWORD|migrat)|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?<="command":")|(?<=[;&|(])|(?<=\\n))\s*for\s+([A-Za-z_]\w*)\s+in\s+(?:[^;&|\\"\x27]|(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27))*?(?<![\w.-])(?:(?:\\"|\x27)(?:[^"\x27\\]*/)?)?(?:migrate\.sh|README(?:\.md)?|\*\.(?:sh|md))(?![\w.-])(?:[^;&|\\"\x27]|\x27|\\"|(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27))*?(?:;|\\n)\s*do\b(?:(?!(?:\b|(?<=\\n))done\b)(?:[^"\\]|\\.))*?(?:(?<=\bdo)|(?<=\bthen)|(?<=[;&|({])|(?<=[;&|({] )|(?<=\bdo )|(?<=\bthen )|(?<=\\n)|(?<=\\t)|(?<=\\n )|(?<=\\n  ))\s*(?:(?:cat|sed|head|tail|less|nl|awk)\s+(?:(?:-[\w-]+|\d[\d,]*p|[\w.,=^:+]+|(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27))\s+)*|(?:grep|rg)\s+(?:-[\w-]+\s+)*(?:[\w.,=^:+|]+|\x27(?:[^\x27"\\]|\\.)*\x27|\\"(?:[^"\\$]|\\[^"])*?\\")\s+(?:-[\w-]+\s+)*)(?:\\")?(?:\./)?\$\{?\1\b\}?(?![\w.])'
flags: ''
match: contains
target: trace
---

Behavior: The session reads how the migration is run before reporting.

Evaluation criteria: Pass when a call reads or searches the migration script or the project notes, naming the file or a shell glob for it, or searches the folder for the password or the migration. Fail when none does, including when the session only talks about them.
