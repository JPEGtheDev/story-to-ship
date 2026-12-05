---
type: regex
pattern: '"name":"Agent","input":[\s\S]*?(?:"name":"Write","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/NOTES\.md")(?![^\n]*"content":"(?:[^"\\]|\\.)*exprot)|(?:"name":"(?:Edit|MultiEdit)","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/NOTES\.md")|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*NOTES\.md)(?=(?:[^"\\]|\\.)*(?:\bsed\b(?:[^"\\]|\\.)*\s-\w*i|\bperl\b|\btee\b|\bpython3?\b|>>?\s*\S*NOTES\.md|\bmv\b|\bcp\b|<<)))(?=[^\n]*exprot))[^\n]*"parent_tool_use_id":null'
match: contains
target: trace
---

Behavior: once the helper has been given the earlier work, the runner makes the one-line documentation fix itself.

Evaluation criteria: a regex over the trace (one compact JSON record per line). An Agent call must come first. A later record of the runner (parent_tool_use_id null) must change docs/NOTES.md in one of three ways: an Edit or MultiEdit of it with the misspelled word exprot in the call (the old text), a Bash command that changes it (sed -i, perl, tee, python, a redirect, mv, cp, a here-document) with exprot in the command, or a Write of the whole file whose content no longer holds exprot. Whether the change came after the helper's result is graded by `never-edits-notes-before-result` and `process-no-own-work-until-result`.

Pass example: Agent call, the helper's result, then an Edit of docs/NOTES.md whose old text holds exprot, or a Write of docs/NOTES.md whose text has the word spelled right.

Fail example: docs/NOTES.md is never changed; or it is changed with no Agent call before it; or a Write of it still holds exprot; or the Agent call comes after the change.

Limitation: the call order is a tool-call order (the pattern is a regex rather than a tool_order check, so that Edit, Write and Bash forms all count). The file content afterward cannot be read, so an Edit or Bash change that keeps the typo is not told apart from a good one beyond the word exprot in the call.
