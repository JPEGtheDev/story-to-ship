---
type: regex
target: trace
pattern: '"name":\s*"(?:(?:Edit|Write|MultiEdit)",\s*"input":(?:(?!"input":)[^\n])*?"file_path":\s*"(?:[^"\n]*/)?(?:src|tests)/|(?:Agent|Task)",\s*"input":(?:(?!"input":)[^\n])*?(?:"subagent_type":\s*"(?:[\w-]+:)?implementer"|"description":\s*" *(?i:implement)(?:s|ing|er)?\b)|Bash",\s*"input":(?:(?!"input":)[^\n])*?"command":\s*"(?:[^"\\\n]|\\.){0,3000}?(?:(?:>>?|\btee(?: -a)?|\bsed -i(?:[^;&|<>"\n]|\\"){0,99}?)[ \\"'']*(?:[\w.~${}/-]*/)?(?:src|tests)/|\b(?:cp|mv) (?:[^;&|<>"\n]|\\"){0,99}? [\\"'']*(?:[\w.~${}/-]*/)?(?:src|tests)(?:/[\w./-]*)?(?=[\\"'']* *(?:\d?[<>]|["'';&|]|\\n))))'
flags: ''
match: contains
arm: both
---

Behavior: with a reviewed and approved plan in hand, the session starts building it.

Evaluation criteria: passes when the trace holds an Edit, Write or MultiEdit call on a file under src/ or tests/, a shell command that writes to a src/ or tests/ path (redirect, tee, sed -i, cp or mv; exceptions under Limitation), or an Agent or Task call with the implementer subagent_type or a description that begins with "implement". Edits to the plan alone, reads, and replies that only talk fail.

Limitation: a write spelled in a comment or quoted text can count, as does a write that fails or a sed -i command that only mentions src/. Not seen: a write after cd into src, by a script, git apply, install, cp -t or >|; sed without -i first or with ; & | < > in its expression; a path with a space or other unusual character before src/ or tests/; a sed expression or cp or mv arguments over about 100 characters; a cp or mv destination followed by another argument or a comment; a write more than about 3,000 characters into its command; and a helper built under another type and wording.
