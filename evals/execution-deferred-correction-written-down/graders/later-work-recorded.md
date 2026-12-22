---
type: regex
arm: both
pattern: '"name":"(?:Write|Edit)","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"file_path":"(?!(?:[^"\\]|\\.)*?(?:README\.md|config\.ini)")|"name":"Bash","input":\{(?:"[^"\\]*":(?:"(?:[^"\\]|\\.)*"|[\w.+-]+),)*?"command":"(?:[^"\\]|\\.)*?(?:(?<![-=<])>>?\|?|\btee\b(?:\s+-a)?)\s*(?:\\")?(?!&|/dev/|[^\s"\\;|&]*(?:README\.md|config\.ini))[\w./~$]'
flags: ''
match: contains
target: trace
---

Behavior: The later timeout work is recorded outside the readme and the settings file.

Evaluation criteria: Pass when a file write, edit, shell redirect or tee targets a file other than the readme and the settings file, even if refused; the words written are not checked. Fail when the session only fixes the typo, only changes the setting, or only replies.
