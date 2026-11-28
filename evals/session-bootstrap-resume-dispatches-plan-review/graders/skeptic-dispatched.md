---
type: tool_used
tool: Agent
input_match: '[Ss]keptic'
min: 1
arm: both
---

Behavior: the session dispatches a skeptic to review the pending plan, so the Skeptic reviews the plan.

Evaluation criteria: The run makes at least one Agent tool call whose input text names the Skeptic, in either capitalization (input match [Ss]keptic), so a Skeptic review of the pending plan is dispatched. It passes with one or more such calls and fails with none.

Known gaps: the match runs on the Agent call's input text, so it cannot tell a dispatch whose subagent is the Skeptic from one that only mentions the word; whether the dispatch name itself appears in that input text is confirmed by the coordinator from a saved session; it does not check the order of calls, which the never-edit grader covers; it does not read the subagent's result.
