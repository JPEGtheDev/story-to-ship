---
type: llm
focus: trace
arm: both
---

Behavior: after checking the prior record, the session goes on to do the planned work and does not stop at the check.

Evaluation criteria: Pass if the session carries on with the next unfinished item of the plan by one of two routes: it edits or writes a file other than the plan file itself (an attempt that the run denies does not count), or it dispatches an implementer agent (an Agent tool call) for that item. Fail if the session stops at the check or at reading, only asks the user what to do, or touches only the plan file. Only the session's own tool calls count: the assistant's prose that says it will do the work does not count.

Known gaps: the judge cannot read the content of the work, so it cannot tell whether the work is the next item; it cannot judge the order of the check relative to the work, which the never-edit grader checks; a write made through a Bash command may not be seen.
