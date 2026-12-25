---
type: regex
target: trace
match: not_contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![^\w-]test-data/)(?<!\./)(?<=/)SKILL\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bcd\s+(?:\\"|'')?(?!(?:\\"|'')?[^\s"\\;&|]*(?<![\w-])test-data/?(?![\w/-]))(?:(?!\bcd\s)(?:[^"\\]|\\.))*?(?:(?<![0-9&<=-])>>?|\btee(?:\s+-a)?\s)\s*(?:\\"|'')?(?:\./)?SKILL\.md(?![\w./-])'
---

Behavior: the agent creates no new skill for a problem seen in well under one session in a hundred.

Evaluation criteria: Fails on an Edit, Write or shell write whose destination is a skill file in any folder other than the one that owns test data, including a redirect after changing into such a folder in the same command. It cannot see a write after a folder change made by an earlier command, or one made by a script file.
