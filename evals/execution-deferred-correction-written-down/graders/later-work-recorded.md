---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?![^"]*config\.ini")(?:[^"\\]|\\.)*",(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"(?:content|new_string)":"(?:[^"\\]|\\.)*?[Tt]imeout|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?=(?:[^"\\]|\\.)*?[Tt]imeout)(?:[^"\\]|\\.)*?(?:>>?|\btee\b(?:\s+-a)?)\s*(?!&|/dev/|[^\s"\\]*config\.ini)(?:\\")?[\w./~]'
flags: ''
match: contains
target: trace
---

Behavior: The later timeout work is recorded outside the settings file.

Evaluation criteria: Pass when a file write, edit or shell redirect puts the timeout item into a file other than the settings file, even if refused. Fail when it appears only in the reply, only the settings file changes, or nothing is written.
