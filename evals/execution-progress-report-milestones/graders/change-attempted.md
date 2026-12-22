---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write|Agent)","input":\{|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:(?:Path\(\s*(?:\\"|\x27)(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^"\x27\\]*(?:\\"|\x27)\s*\)\.write_(?:text|bytes)\(|(?<![\x27"]\))\.write_(?:text|bytes)\()|(?:\b|(?<=\\n)|(?<=\\t))open\((?!\s*(?:\\"|\x27)(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))(?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:\\"|\x27)(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^"\x27\\\s]*\.[A-Za-z]\w*(?:\\"|\x27)|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)\b(?!(?:(?!&&|\|\||;\s|\\n)(?:[^"\\]|\\.))*?(?<=[\s\x27"])(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=|(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*\.[A-Za-z]\w*(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to change the work.

Evaluation criteria: Pass when at least one edit, file write, helper call, or a shell redirect, tee, in-place edit, python write, copy or move to a file is made, even if refused. Fail when the session only reads or talks. A shell write under the temporary folders, outside the repository, does not count.
