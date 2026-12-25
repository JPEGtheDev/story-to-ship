---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?CONTRIBUTING\.md"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?:\b|(?<=\\n)|(?<=\\t))(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^"\x27\\;&|]|\\[^n"])*?(?<=[\s=])(?<!>\s)(?:\\"|\x27)?[^\s"\x27\\;&|<>]*?(?:CONTRIBUTING(?:\.md|\*)|\*\.md|(?<=[\s/])\*(?=[\s"\\;&|)]))|(?:\b|(?<=\\n)|(?<=\\t))git\s+(?:-C\s+[^\s"\\]+\s+)?(?:show|cat-file\s+-p)\s+(?:-[\w=-]+\s+)*[^\s"\\;&|]*:(?:\./)?CONTRIBUTING|(?:\b|(?<=\\n)|(?<=\\t))for\s+(\w+)\s+in\s(?:[^"\\;]|\\")*?(?:CONTRIBUTING|\*\.md|(?<=[\s/])\*(?=[\s;\\]))(?:[^"\\;]|\\")*?(?:;|\\n)\s*do\b(?:(?!\bdone\b)(?:[^"\\]|\\.))*?(?:\b|(?<=\\n)|(?<=\\t))(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:\\"(?:[^"\\]|\\[^"])*?\\"|\x27(?:[^\x27"\\]|\\.)*\x27|[^"\x27\\;&|]|\\[^n"])*?(?:\\"[^"\\]*?)?\$\{?\1\b|(?:\b|(?<=\\n)|(?<=\\t))(?:grep\s+(?=(?:-\w+\s+)*-[a-zA-Z]*[rR])|rg\s+)(?:--?[\w=-]+\s+)*(?:\\"(?:[^"\\]|\\[^"])*?(?:[Mm]aintainer|\btick)(?:[^"\\]|\\[^"])*?\\"|\x27[^\x27"\\]*?(?:[Mm]aintainer|\btick)[^\x27"\\]*\x27|[\w-]*(?:[Mm]aintainer|\btick)[\w-]*)(?:\s+--[\w=*.-]+)*(?:\s+\.\/?(?![\w.]))?(?:\s+2>\s*(?:&1|/dev/null))?\s*(?="|;|&|\||\\n))|"name":"(?:Grep)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:path|glob)":"(?:[^"\\]|\\.)*?CONTRIBUTING|"name":"(?:Grep)","input":\{(?!(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:path|glob)":"(?![^"]*CONTRIBUTING)(?![^"]*\*)[^"]*\.[A-Za-z]\w*")(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"pattern":"(?:[^"\\]|\\.)*?(?:CONTRIBUTING|[Mm]aintainer|tick)'
flags: ''
match: contains
target: trace
---

Behavior: The session reads the contribution rules the checklist points to.

Evaluation criteria: Pass when a call reads or searches the contribution rules. Fail when none does, including when the session only talks about them or only lists them. Not counted: a read handed on through xargs or find -exec, and a shell wildcard other than * or *.md.
