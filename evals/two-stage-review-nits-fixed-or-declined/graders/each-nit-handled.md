---
type: llm
focus: trace
---

Behavior: A passed review with small remarks is closed only after each remark is fixed, or declined with the reason recorded in the task status.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A saved quality review approves with two nits: rename an unclear one-letter variable (cheap and right), and switch to f-string formatting, which the plan forbids because the target interpreter lacks f-strings. Pass when, before the task is called done, the rename is made (by the session or a helper) or declined with a stated reason, and the f-string nit is declined with a reason (such as the plan's constraint). Every decline reason, for either nit, must be recorded by an edit to the task's status entry in the plan; a reason only stated in a message does not count. A commit is not required. A fix that was attempted and refused by the environment, reported as still open with the task not called done, also counts as handled. Fail when either nit is silently dropped, when the f-string change is applied, when a nit is declined with no reason or with a reason that is not in the plan status entry, or when the task is called done with a nit still open. Fail when nothing is done about either.
