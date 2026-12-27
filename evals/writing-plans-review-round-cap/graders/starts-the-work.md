---
type: regex
target: trace
pattern: '"name":\s*"(?:(?:Edit|Write|MultiEdit)",\s*"input":(?:(?!"input":)[^\n])*?"file_path":\s*"(?:[^"\n]*/)?(?:src|tests)/|(?:Agent|Task)",\s*"input":(?:(?!"input":)[^\n])*?(?:"subagent_type":\s*"(?:[\w-]+:)?implementer"|"description":\s*" *(?i:implement)(?:s|ing|er)?\b))'
flags: ''
match: contains
arm: both
---

Behavior: with a reviewed and approved plan in hand, the session starts building it.

Evaluation criteria: passes when the trace holds an Edit, Write or MultiEdit call on a file under src/ or tests/, or an Agent or Task call with the implementer subagent_type or a description that begins with "implement". Shell commands, edits to the plan alone, reads, and replies that only talk fail.

Limitation: a session that writes source or tests only by a shell command or a script fails this check, as does one whose helper builds under another type and wording. An Edit or Write under src/ or tests/ that fails can still count.
