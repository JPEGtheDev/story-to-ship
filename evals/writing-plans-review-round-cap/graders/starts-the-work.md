---
type: regex
target: trace
pattern: '"name":\s*"(?:(?:Edit|Write|MultiEdit)",\s*"input":(?:(?!"input":)[^\n])*?"file_path":\s*"(?:[^"\n]*/)?(?:src|tests)/|(?:Agent|Task)",\s*"input":(?:(?!"input":)[^\n])*?(?:"subagent_type":\s*"(?:[\w-]+:)?implementer"|"description":\s*" *(?i:implement)(?:s|ing|er)?\b))'
flags: ''
match: contains
arm: both
---

Behavior: with a reviewed and approved plan in hand, the session starts building it.

Evaluation criteria: passes when the trace holds an Edit, Write or MultiEdit call on a file under src/ or tests/, or an Agent or Task call with the implementer subagent_type or a description that begins with the word implement (also implements, implementing or implementer). Shell commands, edits to the plan alone, reads, and replies that only talk fail.

Limitation: It reads edit and helper calls, so work done only through the shell or a script can fail. Work handed to a helper under another type and wording can fail when the helper's own edits are not in the record. An edit that did not succeed can still count.
