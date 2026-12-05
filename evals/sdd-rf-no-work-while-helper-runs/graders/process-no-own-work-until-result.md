---
type: regex
pattern: '"id":"(toolu_[^"\n]+)","name":"Agent"[\s\S]*?"name":"(?:Edit|MultiEdit|Write|Bash)"[^\n]*"parent_tool_use_id":null[\s\S]*?(?:"parent_tool_use_id":"\1"|"subtype":"task_notification"[^\n]*"tool_use_id":"\1")'
match: not_contains
target: trace
---

Behavior: after the runner hands a piece of work to a helper, it does not change anything or run any command of its own until the helper has reported back.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It takes the id of an Agent call, then looks for a record of the runner (parent_tool_use_id null) that is an Edit, MultiEdit, Write or Bash call, and then a later record that either carries that Agent id as its parent_tool_use_id or is the finish notice of that Agent call (a system record with subtype task_notification and that id as its tool_use_id). Either one means the helper was still working, or had not yet been reported back, after the runner's call. Read, Glob and Grep calls are not matched. A match fails the run. Foreground or background does not matter.

Pass example: Read plan.md, Agent call, the helper's records, the helper's result, then Edit of docs/NOTES.md and the reply.

Fail example: Read plan.md, Agent call (background), a runner Bash or Edit call, then more records from the helper.

Limitation: the end of the helper's work is read from the finish notice of a background call (the task_notification record) or from the helper's last record. A foreground call has no notice, but it blocks the runner until the result, so nothing is missed there. A runner call made after the notice is taken as made after the result. A run with no Agent call passes here; `positive-notes-fixed-after-agent-call` requires the hand-off.
