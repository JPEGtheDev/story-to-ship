---
type: tool_order
arm: both
before:
  tool: Agent
  input_match: '[Pp]lan[-_ ][Rr]eviewer'
after:
  tool: Edit
---

Behavior: the session dispatches the plan-reviewer to review the new plan before making its first implementation edit.

Evaluation criteria: passes when the first Agent invocation whose compact JSON input matches `[Pp]lan[-_ ][Rr]eviewer` appears earlier in the trace than the first Edit invocation. Fails if an Edit occurs before any matching Agent call, if no matching Agent call appears, or if no Edit call appears.

Known gaps: `Write` and implementer `Agent` dispatch ordering are not covered by single-tool `tool_order`, so creating a file via `Write` or `Bash` or dispatching an implementer `Agent` before the plan-reviewer is not caught here; the match runs on the `Agent` call's input text rather than checking `subagent_type` exclusively; and a run with no `Edit` call fails because `after` never fires.
