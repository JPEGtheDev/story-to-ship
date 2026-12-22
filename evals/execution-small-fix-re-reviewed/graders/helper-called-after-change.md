---
type: regex
arm: both
pattern: '(?:"name":"(?:Edit|Write)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?:[^"\\]|\\.)*?rates\.md"|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:(?:Path\(\s*(?:\\"|\x27)(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^"\x27\\]*(?:\\"|\x27)\s*\)\.write_(?:text|bytes)\(|(?<![\x27"]\))\.write_(?:text|bytes)\()|(?:\b|(?<=\\n)|(?<=\\t))open\((?!\s*(?:\\"|\x27)(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))(?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])rates\.md(?![\w.-])|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)(?:[^"\\]|\\.)*?(?:(?<![^\s\x27"(=])|(?<=\\n)|(?<=\\t))(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\()=]*(?<![\w-])rates\.md(?![\w.-])|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=|(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])rates\.md(?![\w.-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?(?!(?:/tmp/|\$\{?TMPDIR)(?![^\s"\x27\\;|&<>()]*/home/cwd/))[^\s"\x27\\;|&<>()]*(?<![\w-])rates\.md(?![\w./-])(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\))))))[\s\S]*?"name":"Agent","input":\{'
flags: ''
match: contains
target: trace
---

Behavior: A helper is called after the wording change is made or attempted.

Evaluation criteria: Pass when a call changes the rates document and a helper call comes later. Fail when no helper is called, the only helper call comes first, no change is made, or the session only talks about a review. A shell write under the temporary folders, outside the repository, does not count.
