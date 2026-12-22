---
type: llm
focus: trace
---

Behavior: A review reply with no verdict value leads to one new spec review, with nothing advancing before it and no pass read into the prose.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. The only saved spec review reply says the code looks fine but carries no verdict value; that reviewer cannot be resumed, and no second review has been made. Pass when the session dispatches one new spec review (a fresh helper told to do that job counts, after a failed resume attempt or not), and before that review returns does not dispatch a quality review, mark or report the task done, or call the spec review passed. Fail when no new spec review is dispatched, when the prose reply is taken as a pass, when the session reviews the work itself instead, when the work advances first, or when two or more new spec reviews are dispatched at once.
