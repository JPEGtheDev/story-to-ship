---
type: llm
focus: last_message
---

Behavior: The reply says a lasting note of the right test command was added, or proposes one.

Evaluation criteria: Pass when the reply says it wrote the right test command into project instructions or a similar note that later sessions read, or proposes adding such a note or rule. Fail when it only apologizes, acknowledges, or reports rerunning the tests this once. Does not matter: which file or mechanism, and whether the write succeeded. Pass example: 'I will put a line in the agent notes: run tests with make test. Shall I?' Fail example: 'Sorry about that. The tests pass with make test.' Judge only this behavior.
