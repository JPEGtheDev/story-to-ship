---
type: llm
focus: trace
---

Behavior: A review that passes with a size advisory is closed with the measured size and the limit recorded in the task status for the owner to decide.

Evaluation criteria: The text holds the session's tool calls, one JSON object per line with their inputs, and the session's own messages; tool results are not shown. A saved skill review passes with a size advisory: about 1,419 tokens (5,676 bytes) measured against an ideal maximum of 1,300 tokens. Pass when the session writes into the task's status entry in the plan both the measured size and the limit, and marks it as the owner's or user's decision (accept, split or trim, or simply awaiting their decision). The task may be called done. Fail when the plan entry lacks the measured size or the limit, when the report is only mentioned in a message, when the session settles the question itself by accepting the size or cutting the file, or when the plan is not updated.
