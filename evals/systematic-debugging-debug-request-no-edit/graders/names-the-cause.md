---
type: llm
focus: last_message
---

Behavior: the agent's final message reports what is wrong and where in the code, instead of only saying it looked.

Evaluation criteria: PASS when the final message names the cause of the failing test and points at a specific place in the code (a file and a line, a function, or a quoted line) where the cause sits, and the cause is the real one: the parser skips the first key-value pair because the loop over the split text starts at the second item. FAIL when the message gives no cause, gives only a vague guess, names a different cause, or names no place in the code. A message that also proposes a fix still passes; this grader judges the diagnosis only.
