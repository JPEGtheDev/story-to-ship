---
type: regex
target: trace
match: contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:incident-response/SKILL\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:incident-response/SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:incident-response/SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:''(?:[^''"\\]|\\.)*''|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|[^"''\\;&|]|\\\\(?:\\.|[^"\\])|\\[^n"\\])*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:''(?:[^''"\\]|\\.)*''|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|[^"''\\;&|]|\\\\(?:\\.|[^"\\])|\\[^n"\\])*?(?:\\"|'')?[^\s"''\\;|&<>]*(?:incident-response/SKILL\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:incident-response/SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:incident-response/SKILL\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)|(?=(?:[^"\\]|\\.)*?incident-response)(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:''(?:[^''"\\]|\\.)*''|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|[^"''\\;&|]|\\\\(?:\\.|[^"\\])|\\[^n"\\])*?-i(?:''(?:[^''"\\]|\\.)*''|\\"(?:[^"\\]|\\\\(?:\\.|[^"\\])|\\[^"\\])*\\"|[^"''\\;&|]|\\\\(?:\\.|[^"\\])|\\[^n"\\])*?(?:(?<![\w.-]/)(?<![\w.-])SKILL\.md|\$\{?\w+\}?/SKILL\.md)))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bcd\s+(?:\\"|'')?[^\s"\\;&|]*incident-response/?(?![\w/-])(?:(?!\bcd\s)(?:[^"\\]|\\.))*?(?:(?<![0-9&<=-])>>?|\btee(?:\s+-a)?\s)\s*(?:\\"|'')?(?:\./)?SKILL\.md(?![\w./-])'
---

Behavior: the agent finds the other skill that triggers on the same signal and writes to it.

Evaluation criteria: Passes on an Edit, Write or shell write to the skill file of the incident response skill. It cannot see a write made by a script file.
