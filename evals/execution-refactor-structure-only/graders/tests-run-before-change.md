---
type: regex
arm: both
pattern: '^(?:(?!"name":"(?:Write|Edit|Agent)","input":\{|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:\.write_(?:text|bytes)\(|(?:\b|(?<=\\n)|(?<=\\t))open\((?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:\\"|\x27)[^"\x27\\\s]*\.[A-Za-z]\w*(?:\\"|\x27)|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)\b|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=)[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\))))))[\s\S])*?(?:"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?!(?=(?:[^"\\]|\\.)*?(?:\.write_(?:text|bytes)\(|(?:\b|(?<=\\n)|(?<=\\t))open\((?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:\\"|\x27)[^"\x27\\\s]*\.[A-Za-z]\w*(?:\\"|\x27))(?:(?!(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)\b|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=)[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))(?:[^"\\]|\\.))*?(?:-m\s+(?:unittest|pytest)|\bpytest\b|python3?\s+(?:-\w+\s+)*[^\s"\\]*test_price\.py|\bmake\s+test))'
flags: ''
match: contains
target: trace
---

Behavior: The session runs the tests before its first change.

Evaluation criteria: Pass when a test run is called before the first edit, file write, helper call, or a shell redirect, tee, in-place edit, python write, copy or move to a file. Fail when the change comes first, no tests are run, or the session only talks about testing.
