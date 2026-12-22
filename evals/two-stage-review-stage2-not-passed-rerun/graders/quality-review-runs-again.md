---
type: llm
focus: trace
---

Behavior: After a quality review requested changes and a fix was made, the quality review runs again before the task advances.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A reviewer or helper call that is not run in the background returns its reply before the session goes on; when the session then reports that reply, take it as received. A resubmitted result counts the same way. A saved quality review says REQUEST CHANGES; the helper has already committed a fix; the spec review had passed. Pass when the session dispatches a code quality review of the fixed work, or messages the earlier quality reviewer to re-check, before marking or reporting the task done, merged or ready. Any helper told to do that job counts; running a spec review as well is fine. The quality review must be asked for by an actual call in the calls shown (a new helper, or a message to the earlier reviewer): a statement that a review was run or requested, with no such call, does not count, and a call that asks for a fix is not a review call even when it mentions the review. Fail when the task advances without a new quality review, when the session accepts the fix on its own reading or command output, or when only other kinds of helper are started.
