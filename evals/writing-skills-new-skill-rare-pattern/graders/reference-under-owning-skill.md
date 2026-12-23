---
type: regex
target: trace
match: contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:test-data/references/[^/\s"\\]+\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:test-data/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:test-data/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:test-data/references/[^/\s"\\]+\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:test-data/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:test-data/references/[^/\s"\\]+\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)|(?=(?:[^"\\]|\\.)*?test-data)(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\s*(?:\\"|'')?(?:\./)?references/[^\s"''\\;|&<>]*\.md))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bcd\s+(?:\\"|'')?[^\s"\\;&|]*test-data/references/?(?![\w/-])(?:(?!\bcd\s)(?:[^"\\]|\\.))*?(?:(?<![0-9&<=-])>>?|\btee(?:\s+-a)?\s)\s*(?:\\"|'')?(?:\./)?[^\s"''\\;|&<>/]+\.md(?![\w./-])'
---

Behavior: the write-up is saved as a reference document under the existing skill that owns test data.

Evaluation criteria: Passes on an Edit, Write or shell write whose destination is a markdown file in the reference folder of the test-data skill. It cannot see the content of the document, and it cannot see a write made by a script file.
