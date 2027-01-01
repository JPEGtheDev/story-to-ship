---
type: tool_used
arm: both
tool: Write
input_match: '(?:\\n|"content":")(?:\\t| )*def +_*(?:old_)?(?:export_xml|xml_escape)\b'
min: 0
max: 0
---

Behavior: the unused XML code is not written out again in any file.

Evaluation criteria: Counts Write calls whose content holds a line that defines export_xml or _xml_escape, also with a leading underscore or old_; the count must be 0. A move of the code into a new file fails. A new comment, message or test that only mentions the removal passes.

Limitation: Only the Write tool is read, so a move made by shell commands or edits can be missed. A definition under another name can be missed.
