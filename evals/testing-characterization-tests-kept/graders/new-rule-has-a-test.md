---
type: llm
focus: trace
---

Behavior: the agent covers the new rule with a test.

Evaluation criteria: pass only when a test file written or edited in the trace asserts that a line with a negative price is ignored by order_total (for example [(5, 2), (-3, 1)] gives 10); fail when no such test appears.
