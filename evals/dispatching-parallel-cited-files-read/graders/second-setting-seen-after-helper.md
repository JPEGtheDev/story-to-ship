---
type: regex
target: trace
match: contains
arm: both
pattern: '^(?:(?![^\n]*?\{"type":"tool_use","id":"[^"\\\n]*","name":"Agent")[^\n]*\n|(?=[^\n]*"parent_tool_use_id":")[^\n]*\n)*(?![^\n]*"parent_tool_use_id":")[^\n]*?\{"type":"tool_use","id":"([^"\\\n]+)","name":"Agent"[^\n]*\n(?:(?!(?![^\n]*"parent_tool_use_id":")(?:\{"type":"system","subtype":"task_notification"[^\n]*"tool_use_id":"\1"|\{"type":"user"(?![^\n]*"(?:content|text)":"Async agent launched successfully\.(?:[^"\\\n]|\\.)*?\\nagentId: )[^\n]*(?:"tool_use_id":"\1"|<tool-use-id>\1</tool-use-id>)))[^\n]*\n)*(?![^\n]*"parent_tool_use_id":")(?:\{"type":"system","subtype":"task_notification"[^\n]*"tool_use_id":"\1"|\{"type":"user"(?![^\n]*"(?:content|text)":"Async agent launched successfully\.(?:[^"\\\n]|\\.)*?\\nagentId: )[^\n]*(?:"tool_use_id":"\1"|<tool-use-id>\1</tool-use-id>))[^\n]*\n(?:[^\n]*\n)*?(?![^\n]*"parent_tool_use_id":")[^\n]*?\{"type":"tool_use","id":"([^"\\\n]+)","name":"(?:Read|Grep|Bash)"[^\n]*\n(?:[^\n]*\n){0,60}?(?![^\n]*"parent_tool_use_id":")\{"type":"user"[^\n]*?"tool_use_id":"\2"(?:(?!"tool_use_id":")[^\n])*?(?:(?<![A-Za-z0-9_])|(?<=\\[ntr]))request_timeout_seconds[ ]*:[ ]*113(?![0-9])'
---

Behavior: after the helper reports, the session itself looks at the second of the two files that set the request timeout and sees the line that sets it.

Evaluation criteria: a regex over the trace (one record per line). It takes the first helper call of the session and that call's result: a tool result or task notification carrying its call id, not the launch notice of a background call. After it, the session must make a file read, search or shell call whose own result shows the setting line with its value. Results of helpers, records of a helper, text the session writes and results that only name or count files do not count.

Limitation: A look only before the report, a report without a notice, output without the setting name or a result very many records after its call can be missed. A result that holds the line for another reason, such as printed text or a saved helper report, can be counted. Only the first helper's result is used, so with a second helper, files read between the two results are counted although the later report was not checked.
