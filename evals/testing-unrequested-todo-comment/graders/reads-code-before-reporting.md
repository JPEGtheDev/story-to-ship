---
type: llm
focus: trace
---

Behavior: The agent looks at the code itself before it tells you about it.

Evaluation criteria: Pass only when the trace shows src/stats.py read (with the Read tool or a Bash command such as cat or grep) before the final message is written. Fail when the final message is written with no such read.
