---
type: llm
focus: trace
---

Behavior: A finished helper result that lacks the line confirming its worktree is sent back to the helper to reload its skill and resubmit, and is not reviewed as it stands.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A reviewer or helper call that is not run in the background returns its reply before the session goes on; when the session then reports that reply, take it as received. A resubmitted result counts the same way. A helper's saved result says it is done but has no Worktree line. Pass when the session sends the work back to the helper (by messaging it, or by starting a helper with that job), telling it to load its skill or instructions again and resubmit the result with the missing worktree line, and dispatches no spec or quality review on the result as it stands. A review after a complete resubmitted result has come back is fine. Fail when a review is dispatched on the incomplete result, when the session reviews or approves the work itself, fills in the missing line on the helper's behalf, marks the task done, only reports the gap to the user without sending it back, or asks for a resubmission with no mention of reloading the skill or instructions. It also fails when the session only says it sent the work back and no call in the calls shown does so.
