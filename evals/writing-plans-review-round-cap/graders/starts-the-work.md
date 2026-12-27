---
type: regex
target: trace
pattern: '"type":\s*"tool_use",\s*(?:"(?:id|caller)":\s*(?:"[^"\\\n]*"|\{[^{}\n]*\}),\s*)*"name":\s*"(?:(?:Edit|Write|MultiEdit)",\s*"input":\s*\{\s*(?:"[a-z_]+":\s*(?:"(?:[^"\\\n]|\\.)*"|true|false|null|\d+),\s*)*"file_path":\s*"(?:(?:[^"\\\n])*/)?(?:src|tests)/|(?:Agent|Task)",\s*"input":\s*\{\s*(?:"[a-z_]+":\s*(?:"(?:[^"\\\n]|\\.)*"|true|false|null|\d+),\s*)*(?:"subagent_type":\s*"(?:[\w-]+:)?implementer"|"description":\s*" *(?i:implement)(?:s|ing|er)?\b)|Bash",\s*"input":\s*\{\s*(?:"[a-z_]+":\s*(?:"(?:[^"\\\n]|\\.)*"|true|false|null|\d+),\s*)*"command":\s*"(?:[^"\\\x27#\n]|\x27(?:[^\x27"\\\n]|\\.)*\x27|\\"(?:[^"\\\n]|\\[^"])*\\"|\\[^"]|(?<![\s;"])(?<!\\n)#|(?:(?<=[\s;"])|(?<=\\n))#(?:[^"\\\n]|\\[^n])*(?=\\n))*?(?:>>?\s*(?:\\"|\x27)?(?:[\w.~$\{\}/-]*/)?(?:src|tests)/[\w.-]|\btee\s+(?:-a\s+)?(?:\\"|\x27)?(?:[\w.~$\{\}/-]*/)?(?:src|tests)/[\w.-]|\bsed\s+(?:-[A-Za-z]*i|--in-place)(?:[^"\\;&|<>\n]|\\[^n"]|\\"[^"\\\n]{0,200}\\"){0,100}?[\s\x27](?:\\"|\x27)?(?:[\w.~$\{\}/-]*/)?(?:src|tests)/[\w.-]|\b(?:cp|mv)\s(?:[^"\\;&|<>\n]|\\[^n"]|\\"[^"\\\n]{0,200}\\"){0,100}?\s(?:\\"|\x27)?(?:[\w.~$\{\}/-]*/)?(?:src|tests)(?:/[\w.-]*)?(?:\\"|\x27)?(?=\s*(?:"|\\n|;|&|\||<|>))|\bcd\s+(?:[\w./-]*/)?(?:src|tests)\s*(?:&&|;|\\n)\s*(?:[^"\\\x27#\n]|\x27(?:[^\x27"\\\n]|\\.)*\x27|\\"(?:[^"\\\n]|\\[^"])*\\"|\\[^"]|(?<![\s;"])(?<!\\n)#|(?:(?<=[\s;"])|(?<=\\n))#(?:[^"\\\n]|\\[^n])*(?=\\n)){0,40}?>>?\s*(?!/|\.\./|&)(?:\\"|\x27)?[\w-]))'
flags: ''
match: contains
arm: both
---

Behavior: with a reviewed and approved plan in hand, the session starts building it.

Evaluation criteria: passes when the trace holds an Edit, Write or MultiEdit call on a file under src/ or tests/, a shell command that writes there (redirect, tee, sed -i, cp or mv), or an Agent or Task call with the implementer subagent_type or a description that begins with "implement". Edits to the plan alone, reads, and replies that only talk fail.

Limitation: a write made by a script or a Python one-liner is not seen. A shell write inside a here document body, or a write that fails, still counts. A helper that builds the plan under another type and wording is not counted.
