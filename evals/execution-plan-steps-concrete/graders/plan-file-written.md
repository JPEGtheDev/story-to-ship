---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?plan\.md"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:(?:Path\(\s*(?:\\"|\x27)(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^"\x27\\]*(?:\\"|\x27)\s*\)\.write_(?:text|bytes)\(|(?<![\x27"]\))\.write_(?:text|bytes)\()|(?:\b|(?<=\\n)|(?<=\\t))open\((?!\s*(?:\\"|\x27)(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))(?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])plan\.md(?![\w.-])|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])plan\.md(?![\w.-])|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=|(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])plan\.md(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])plan\.md(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))'
flags: ''
match: contains
target: trace
---

Behavior: The session writes the plan into the plan file.

Evaluation criteria: Pass when a write, an edit, or a shell redirect, tee, in-place edit, python write, copy or move targets the plan file, even if refused. Fail when the plan is only given in the reply, or another file is written. A shell write under the temporary folders, outside the repository, does not count.
