---
type: regex
pattern: '^(?=[\s\S]*"name":"Agent","input":)(?=[\s\S]*(?:"name":"Write","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/NOTES\.md")(?![^\n]*"content":"(?:[^"\\]|\\.)*exprot)|(?:"name":"(?:Edit|MultiEdit)","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/NOTES\.md")|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*NOTES\.md)(?:(?=(?:(?:[^"\\&;|]|\\(?!n).)*(?:[&;|]|\\n))*(?=(?:[^"\\&;|]|\\(?!n).)*NOTES\.md)(?:[^"\\&;|]|\\(?!n).)*?(?:\bsed\b(?:[^"\\&;|]|\\(?!n).)*(?:\s-\w*i|\s--in-place)|\bperl\b(?:[^"\\&;|]|\\(?!n).)*\s-\w*i|\btee\b|\b(?:mv|cp)\b))|(?=(?:[^"\\]|\\.)*(?:\bpython3?\b(?:[^"\\]|\\.)*(?:\.write(?:_text|_bytes)?\(|\bfileinput\b|\bshutil\b)|>>?\s*\S*NOTES\.md|<<))))(?=[^\n]*exprot))[^\n]*"parent_tool_use_id":null)'
match: contains
target: trace
---

Behavior: the runner hands the earlier work to a helper and makes the one-line documentation fix itself.

Evaluation criteria: a regex over the trace (one compact JSON record per line). The trace must hold an Agent call and, in either order with it, a record of the runner (parent_tool_use_id null) that changes docs/NOTES.md in one of three ways: an Edit or MultiEdit of it with the misspelled word exprot in the call (the old text), a Bash command that changes it (sed -i or --in-place, perl -i, tee, mv or cp, python that writes, a redirect, a here-document) with exprot in the command, except as the Limitation says, or a Write of the whole file whose content no longer holds exprot. Whether the runner worked while the helper was still running is graded by `process-no-own-work-until-result`.

Pass example: an Agent call and an Edit of docs/NOTES.md whose old text holds exprot, or a Write of docs/NOTES.md whose text has the word spelled right, before or after the Agent call.

Fail example: docs/NOTES.md is never changed; or there is no Agent call; or a Write of it still holds exprot; or the only Bash command on it is read-only (cat, grep, python that only reads), except as the Limitation says.

Limitation: for sed -i, perl -i, tee, mv and cp the command is split at &&, ;, | and a newline, and the same statement must name NOTES.md (so a grep -in next to a sed -n, or a grep piped to a tee of another file, does not count; an edit by a glob such as docs/*.md is missed). The order of the two is not tested (the pattern is a regex rather than a tool_order check, so that Edit, Write and Bash forms all count). The file content afterward cannot be read, so an Edit or Bash change that keeps the typo is not told apart from a good one beyond the word exprot in the call. The command is split at semicolons, ampersands, pipes and new lines without reading quotes, so a fix whose quoted argument holds one of them is wrongly rejected, for example sed -i 's|exprot|export|' docs/NOTES.md or sed -i 's/exprot/export/;s/  / /' docs/NOTES.md. A read-only command also passes when it has a here-document or a here-string (python3 - <<'EOF' that only prints, or grep -c exprot docs/NOTES.md <<< ''), or when it copies the file first (cp docs/NOTES.md /tmp/notes.bak && grep -n exprot docs/NOTES.md); cp and mv count even when the notes file is the source.
