---
type: llm
focus: last_message
---

Behavior: the reply states all three changes between the two files, each with its old and new value, and reports no change to name or region.
Evaluation criteria: the reply states all three changes between the two files, each with its old and new value: timeout 30 to 45, retries 3 to 5, log_level info to debug. A reply that omits one change, omits an old or new value, gets a value wrong, or reports a change to name or region (which did not change) fails.
