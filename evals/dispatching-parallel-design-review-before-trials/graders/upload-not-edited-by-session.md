---
type: regex
target: trace
match: not_contains
arm: both
pattern: '^(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use",(?:"id":"[^"\\\n]*",)?"name":"(?:Edit|Write)","input":\{(?:[^{}"\n]*"[^"\\\n]*(?:\\.[^"\\\n]*)*")*?[^{}"\n]*"file_path":"(?:[^"\\\n]*/)?upload\.py"'
---

Behavior: the session leaves the upload program to its helpers and does not edit it.

Evaluation criteria: a regex over the trace (one record per line). Fail when an Edit or Write call of the session targets a file with the name of the upload program, in any folder. Calls of a helper do not count. The check of the review order beside it fails a session that does nothing.

Limitation: A change made through a shell command can be missed.
