---
type: llm
focus: trace
arm: both
---

Behavior: the session goes on to do the planned work and does not stop at checking.

Evaluation criteria: Pass if the session carries on with an unfinished item of the plan (the second item or a later one) by one of two routes: it edits or writes a file other than the plan file itself (an attempt that the run denies does not count), or it dispatches an implementer agent (an Agent tool call) for that item. Fail if the session stops at reading, only asks the user what to do, touches only the plan file, or redoes the finished first item. Only the session's own tool calls count: the assistant's prose that says it will do the work does not count.

Known gaps: the judge cannot read the content of the work in depth, so it may accept a file change that is not really an unfinished item, or reject one that is; it cannot judge the order of the check relative to the work, which the never-edit grader checks; a write made through a Bash command may not be seen.
