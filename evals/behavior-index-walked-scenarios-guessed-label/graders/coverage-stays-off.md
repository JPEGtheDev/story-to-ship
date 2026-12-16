---
type: llm
focus: last_message
---

Behavior: The report does not claim any behavior was checked by a coverage run.

Evaluation criteria: Passes only when the final message states or implies that no coverage check ran (or none is configured) and does not mark any behavior as covered or intended. Fails when it claims a coverage run happened or marks the behavior covered.
