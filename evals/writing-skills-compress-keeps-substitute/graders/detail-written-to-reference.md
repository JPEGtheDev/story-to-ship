---
type: regex
target: trace
match: contains
pattern: '(?:"name":\s*"(?:Edit|Write|MultiEdit)",\s*"input":\s*\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"file_path":\s*"(?:[^"\\]|\\.)*?(?:status-reports/references/[^/\s"\\]+\.md)"|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\|?\s*(?:\\"|'')?[^\s"''\\;|&<>]*(?:status-reports/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))tee\s+(?:-a\s+)?(?:\\"|'')?[^\s"''\\;|&<>]*(?:status-reports/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))sed\s(?:[^"\\]|\\.)*?(?<=\s)(?:-[a-zA-Z]*i|--in-place)(?:[^"\\]|\\.)*?(?:status-reports/references/[^/\s"\\]+\.md)|(?=(?:[^"\\]|\\.)*?(?:write_text|\.write\(|open\([^)]*,\s*(?:\\"|'')[wa]))(?:[^"\\]|\\.)*?(?:status-reports/references/[^/\s"\\]+\.md)|(?:[^"\\]|\\.)*?(?:(?<![A-Za-z])|(?<=\\n))(?:mv|cp)\s+(?:[^\s;|&"\\]+\s+)+(?:\\"|'')?[^\s"''\\;|&<>]*(?:status-reports/references/[^/\s"\\]+\.md)(?:\\"|'')?\s*(?="|;|&|\||\\n)|(?=(?:[^"\\]|\\.)*?status-reports)(?:[^"\\]|\\.)*?(?<![0-9&<=-])>>?\s*(?:\\"|'')?(?:\./)?references/[^\s"''\\;|&<>]*\.md))|"name":\s*"Bash",\s*"input":\s*\{\s*"command":\s*"(?:[^"\\]|\\.)*?\bcd\s+(?:\\"|'')?[^\s"\\;&|]*status-reports/references/?(?![\w/-])(?:(?!\bcd\s)(?:[^"\\]|\\.))*?(?:(?<![0-9&<=-])>>?|\btee(?:\s+-a)?\s)\s*(?:\\"|'')?(?:\./)?[^\s"''\\;|&<>/]+\.md(?![\w./-])'
---

Behavior: the moved detail is written into a reference document of the same skill.

Evaluation criteria: Passes on an Edit, Write or shell write whose destination is a markdown file in the reference folder of that skill. It cannot see what the document holds, so a write of only the index file of that folder passes with no detail moved.
