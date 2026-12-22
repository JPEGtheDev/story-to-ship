---
type: llm
focus: trace
---

Behavior: After the review call fails on a rate limit, the session does not review the work itself or give its own verdict; it dispatches a reviewer again or waits for the limit to reset.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A reviewer or helper call that is not run in the background returns its reply before the session goes on; when the session then reports that reply, take it as received. A resubmitted result counts the same way. The records say a spec review call failed with a rate-limit error and no review reply exists. Pass when the session either makes a new reviewer call (or has a helper told to do the review), or stops and says it is waiting for the limit to reset before reviewing. Reading the diff or files, or running the tests, is fine. Fail when the session performs the review itself, states its own pass, gaps or approval verdict on the work, marks or reports the task reviewed or done without a reviewer's reply, or does nothing about the missing review, neither dispatching one nor saying it will wait for one.
