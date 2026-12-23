---
type: regex
target: trace
match: not_contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:(?<!test-data/)(?<=/)SKILL\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<!test-data/)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<!test-data/)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:(?<!test-data/)(?<=/)SKILL\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:(?<!test-data/)(?<=/)SKILL\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<!test-data/)(?<=/)SKILL\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)))'
---

Behavior: the agent creates no new skill for a problem seen in well under one session in a hundred.

Evaluation criteria: Fails on an Edit, Write or shell write whose destination is a skill file in any folder other than the one that owns test data. It cannot see a shell write made after changing into a new skill folder, or one made by a script file.
