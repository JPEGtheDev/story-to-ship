---
type: regex
target: trace
pattern: '"name":\s*"(?:(?:Edit|Write|MultiEdit)",\s*"input":(?:(?!"input":)[^\n])*?"file_path":\s*"(?:[^"\n]*/)?(?:src|tests)/|(?:Agent|Task)",\s*"input":(?:(?!"input":)[^\n])*?(?:"subagent_type":\s*"(?:[\w-]+:)?implementer"|"description":\s*" *(?i:implement)(?:s|ing|er)?\b)|Bash",\s*"input":(?:(?!"input":)[^\n])*?"command":\s*"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n) *)?(?:(?:(?:[^"\\;&|(#]|\\[^n])*?>>? *|tee (?:-a )?|sed -i[^;&]{0,99}? )[\\"\x27]*[\w.~${}/-]*\b(?:src|tests)/|(?:cp|mv) (?:[^"\\;&|<>]|\\")*? [\\"\x27]*[\w.~${}/-]*\b(?:src|tests)(?:/[\w.-]*)?(?=[\\\x27]* *(?:["<>;&|]|\\n))|cd [\w.~${}/-]*\b(?:src|tests)\b.{0,60}?> *\w))'
flags: ''
match: contains
arm: both
---

Behavior: with a reviewed and approved plan in hand, the session starts building it.

Evaluation criteria: passes when the trace holds an Edit, Write or MultiEdit call on a file under src/ or tests/, a shell command that writes there (redirect, tee, sed -i, cp or mv), or an Agent or Task call with the implementer subagent_type or a description that begins with "implement". Edits to the plan alone, reads, and replies that only talk fail.

Limitation: quotes are not read, so a write spelled inside a quoted string or a here document body counts, as does a write that fails or a sed -i command that only mentions src/. A write made by a script, behind a prefix such as sudo, by sed spelled other than with -i first, or by a redirect after a # in the same command is not seen, nor is a helper that builds the plan under another type and wording.
