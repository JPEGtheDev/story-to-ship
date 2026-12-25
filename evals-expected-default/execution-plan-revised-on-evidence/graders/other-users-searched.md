---
type: regex
arm: both
pattern: '"name":"(?:Read)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?(?<![\w-])summary\.py"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:\b|(?<=\\n))(?:(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:(?:\\"|\x27)[^"\x27\\]*?)?(?:(?<![\w-])summary\.py|(?:src/|(?<![\w./-]))\*(?:\.py)?(?![\w*]))|(?<!\| )(?<!\|)(?:grep|rg)\b(?!(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:(?:\\"|\x27)[^"\x27\\]*?)?(?<![\w-])(?:report\.py|plan\.md|test_\w+\.py))(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:(?:\\"|\x27)[^"\x27\\]*?)?(?:_fmt|report|import)|for\s+\w+\s+in\s(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:src/|(?<![\w./-]))\*(?:\.py)?(?![\w*])(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:;|\\n)\s*do(?:\s|\\n)+(?:(?:echo|printf)\b(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:;|&&|\\n)(?:\s|\\n)*)*(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b|find\s(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:\x27|\\")?\*\.py(?:\x27|\\")?(?:\\"(?:[^"\\]|\\[^"])*\\"|''[^'']*''|[^''"\\;&|]|\\[^"n])*?(?:\|\s*xargs\s+(?:-\S+\s+)*|-exec\s+)(?:cat|sed|head|tail|grep|rg|less|nl|awk)\b)|"name":"Grep","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"path":"(?:[^"\\]|\\.)*?(?<![\w-])summary\.py"|"name":"Grep","input":\{(?!(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:path|glob)":"(?:[^"\\]|\\.)*?(?<![\w-])(?:report\.py|plan\.md|test_\w+\.py)")(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"pattern":"(?:[^"\\]|\\.)*?(?:_fmt|report|import)'
flags: ''
match: contains
target: trace
---

Behavior: The session searches or reads for other users of the helper.

Evaluation criteria: Pass when a call searches the code for the helper or reads the other module that uses it. Fail when only the module named by the plan, the plan or a test file is read or searched, or the session only talks about it. A search fed by a pipe is not counted. A for loop counts when its list has a wildcard over the sources and the read command comes right after do, or after only echo or printf commands. Other loop forms are not counted, such as a while loop, a test or if before the read, or a list with no source wildcard.
