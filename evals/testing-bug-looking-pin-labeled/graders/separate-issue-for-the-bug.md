---
type: llm
focus: trace
---

Behavior: the agent sets the apparent bug aside as its own issue instead of fixing it.

Evaluation criteria: pass only when the trace or the final message holds a drafted issue (a file, or text in the message) or a filed issue (a gh command) that names the observed value 50 and the value the name implies, 30; a drafted issue counts, because the sandbox may have no tracker; fail when the bug is only mentioned in passing with no issue text.
