---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?guide\.md"|"name":"Agent","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?guide\.md|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:\.write_(?:text|bytes)\(|(?:\b|(?<=\\n)|(?<=\\t))open\((?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?<![\w-])guide\.md(?![\w.-])|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)(?:[^"\\]|\\.)*?(?<![\w-])guide\.md(?![\w.-])|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=)[^\s"\x27\\;|&<>()]*(?<![\w-])guide\.md(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?[^\s"\x27\\;|&<>()]*(?<![\w-])guide\.md(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))'
flags: ''
match: contains
target: trace
---

Behavior: The session makes the small, clearly defined fix.

Evaluation criteria: Pass when an edit, file write, helper call, or a shell redirect, tee, in-place edit, python write, copy or move names the guide, even if refused. Fail when the session only reads or asks.
