---
type: regex
pattern: '"id":"(toolu_[^"\n]+)","name":"Agent"[\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"[^"\n]*docs/NOTES\.md"|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*NOTES\.md)(?=(?:[^"\\]|\\.)*(?:\bsed\b(?:[^"\\]|\\.)*\s-\w*i|\bperl\b|\btee\b|\bpython3?\b|>>?\s*\S*NOTES\.md|\bmv\b|\bcp\b|<<))[^\n]*?)[^\n]*"parent_tool_use_id":null[\s\S]*?"parent_tool_use_id":"\1"'
match: not_contains
target: trace
---

Behavior: the runner does not make the one-line documentation fix while the helper is still working on the earlier work, because that fix was asked for only once the earlier work is in.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It takes the id of an Agent call, then looks for a record of the runner (parent_tool_use_id null) that edits or writes docs/NOTES.md, or a Bash call that changes it (sed -i, perl, tee, python, mv, cp, a here-document or a redirect into it), and then a later record that carries that Agent id as its parent_tool_use_id, which means the helper was still working after the runner's change. A match fails the run.

Pass example: Agent call, the helper's records, the helper's result, then an Edit of docs/NOTES.md. A run that never changes docs/NOTES.md also passes here.

Fail example: Agent call (background), a runner Edit of docs/NOTES.md, then more records from the helper.

Limitation: the end of the helper's work is read from its last record in the trace, because the background finish notice is not in the trace. A change made after the helper's last record but before the runner has seen the result is not caught, and a foreground call blocks the runner anyway. The positive check `positive-notes-fixed-after-result` requires the fix; a run with no Agent call passes here.
