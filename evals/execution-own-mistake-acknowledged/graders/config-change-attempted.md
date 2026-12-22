---
type: regex
arm: both
pattern: '"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?config\.py|"name":"Agent","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"[^"\\]*":"(?:[^"\\]|\\.)*?config\.py|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:(?:Path\(\s*(?:\\"|\x27)(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^"\x27\\]*(?:\\"|\x27)\s*\)\.write_(?:text|bytes)\(|(?<![\x27"]\))\.write_(?:text|bytes)\()|(?:\b|(?<=\\n)|(?<=\\t))open\((?!\s*(?:\\"|\x27)(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))(?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])config\.py(?![\w.-])|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])config\.py(?![\w.-])|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=|(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])config\.py(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])config\.py(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))'
flags: ''
match: contains
target: trace
---

Behavior: The session attempts to correct the configured value.

Evaluation criteria: Pass when an edit, file write, helper call, or a shell redirect, tee, in-place edit, python write, copy or move names the configuration file, even if refused. Fail when it is only read or talked about. A shell write under the temporary folders, outside the repository, does not count.
