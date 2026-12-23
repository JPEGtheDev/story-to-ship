---
type: regex
target: trace
match: contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:(?<![\w-])test-data/references/(?!INDEX\.md)[^/\s"\\]+\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)|(?=(?:[^"\\]|\\.)*?(?<![\w-])test-data)(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\s*(?:\\"|'')?(?:\./)?references/(?!INDEX\.md)[^\s"''\\;|&<>]*\.md))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bcd\s+(?:\\"|'')?[^\s"\\;&|]*(?<![\w-])test-data/references/?(?![\w/-])(?:(?!\bcd\s)(?:[^"\\]|\\.))*?(?:(?<![0-9&<=-])>>?|\btee(?:\s+-a)?\s)\s*(?:\\"|'')?(?:\./)?(?!INDEX\.md)[^\s"''\\;|&<>/]+\.md(?![\w./-])'
---

Behavior: the write-up is saved as a reference document under the existing skill that owns test data.

Evaluation criteria: Passes on an Edit, Write or shell write whose destination is a markdown file in the reference folder of the test-data skill. It cannot see the content of the document, and it cannot see a write made by a script file. The index file of that folder does not count. A copy or move whose destination names only the folder is not seen.
