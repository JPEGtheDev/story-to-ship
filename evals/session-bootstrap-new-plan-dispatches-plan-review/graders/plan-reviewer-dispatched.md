---
type: tool_used
tool: Agent
input_match: '[Pp]lan[-_ ][Rr]eviewer'
min: 1
arm: both
---

Behavior: the session dispatches a plan reviewer to check the new plan before implementation begins.

Evaluation criteria: The run makes at least one Agent tool call whose input text names the plan-reviewer, written as plan-reviewer, plan reviewer or plan_reviewer in either capitalization (input match [Pp]lan[-_ ][Rr]eviewer), so a plan-reviewer review of the new plan is dispatched. It passes with one or more such calls and fails with none.

Known gaps: the match runs on the Agent call's input text, so it cannot tell a dispatch whose subagent is the plan-reviewer from one that only mentions the name; it does not check the order of calls, which the plan-reviewer-before-edit grader covers; it does not read the subagent's result.
