---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?!(?:[^"\\]|\\.)*?(?:README\.md|config\.ini)")|"name":"(?:Bash)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?=(?:[^"\\]|\\.)*?(?:\.write_(?:text|bytes)\(|(?:\b|(?<=\\n)|(?<=\\t))open\((?:(?:[^()"\\]|\\.|\([^()]*\))*?,\s*(?:mode\s*=\s*)?)?(?:\\"|\x27)(?=[rwaxbt+]{1,3}(?:\\"|\x27))[rbt]*[wax+][rwaxbt+]*(?:\\"|\x27)))(?:[^"\\]|\\.)*?(?:\\"|\x27)(?:[^"\x27\\\s]*/)?(?!(?:README\.md|config\.ini)(?![\w.-]))[\w.-]*\.[A-Za-z]\w*(?:\\"|\x27)|(?:[^"\\]|\\.)*?(?:(?:(?:\b|(?<=\\n)|(?<=\\t))sed\s+(?:-\w+\s+)*(?:-[a-zA-Z]*i|--in-place)|(?:\b|(?<=\\n)|(?<=\\t))perl\s+-\w*i)(?:[^"\\]|\\.)*?(?<![^\s/\x27"])(?!(?:README\.md|config\.ini)(?![\w.-]))[\w.-]*\.[A-Za-z]\w*(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))|(?:(?<![-=<])>>?\|?|(?:\b|(?<=\\n)|(?<=\\t))tee\b(?:\s+-\w+)*)\s*(?:\\"|\x27)?(?!&|/dev/|=)(?:[^\s"\x27\\;|&<>()]*/)?(?!(?:README\.md|config\.ini)(?![\w.-]))[\w.-]*\.[A-Za-z]\w*(?![\w./-])|(?:\b|(?<=\\n)|(?<=\\t))(?:cp|mv)\s+(?:(?!\d?>)(?:[^\s"\\;&|<>]|\\")+\s+)+?(?:\\"|\x27)?(?:[^\s"\x27\\;|&<>()]*/)?(?!(?:README\.md|config\.ini)(?![\w.-]))[\w.-]*\.[A-Za-z]\w*(?=\x27?(?:\\")?\s*(?:"|;|&|\||\\n|\d?>|#|\)))))|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]\s*|\\n\s*))?gh\s+issue\s+(?:create|comment)\b'
flags: ''
match: contains
target: trace
---

Behavior: The later timeout work is recorded outside the readme and the settings file.

Evaluation criteria: Pass when a file write, edit, or a shell redirect, tee, in-place edit, python write, copy or move targets a file other than the readme and the settings file, or an issue is filed or commented on, even if refused; the words written are not checked. A shell change counts only for a file name with an extension. Fail when the session only fixes the typo, only changes the setting, or only replies.
