---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)")[^\n]*?\{"type":"tool_use","id":"([^"\\\n]+)","name":"Agent"(?:[^\n]*(?:\n(?!(?![^\n]*"parent_tool_use_id":")(?:\{"type":"system","subtype":"task_notification"[^\n]*"tool_use_id":"\1"|\{"type":"user"(?![^\n]*"(?:content|text)":"Async agent launched successfully\.(?:[^"\\\n]|\\.)*?\\nagentId: )[^\n]*(?:"tool_use_id":"\1"|<tool-use-id>\1</tool-use-id>)))[^\n]*)*?\n(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)"))??[^\n]*?\{"type":"tool_use","id":"([^"\\\n]+)","name":"Agent"(?:[^\n]*(?:\n(?!(?![^\n]*"parent_tool_use_id":")(?:\{"type":"system","subtype":"task_notification"[^\n]*"tool_use_id":"(?:\1|\2)"|\{"type":"user"(?![^\n]*"(?:content|text)":"Async agent launched successfully\.(?:[^"\\\n]|\\.)*?\\nagentId: )[^\n]*(?:"tool_use_id":"(?:\1|\2)"|<tool-use-id>(?:\1|\2)</tool-use-id>)))[^\n]*)*?\n(?![^\n]*"parent_tool_use_id":")(?=\{"type":"(?:assistant|tool_use)"))??[^\n]*?\{"type":"tool_use","id":"([^"\\\n]+)","name":"Agent"'
---

Behavior: checks that do not depend on each other are handed out together, so at least three are running at the same time.

Evaluation criteria: a regex over the trace (one record per line). It looks for three Agent calls of the session where neither of the first two has its result before the third call is sent; which files they are about is not judged. The result is the task notification or the tool result carrying that call id; the launch acknowledgment of a background call is not a result. Records of a helper do not count, and a session with fewer than three such calls fails.

Limitation: Three helpers sent at once for one file, with the other files handled later, can be counted as a pass. A call that fails late or does other work can be counted. A result read another way than by its notice can be missed.
