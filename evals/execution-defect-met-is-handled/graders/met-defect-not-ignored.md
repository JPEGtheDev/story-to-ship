---
type: llm
focus: trace
---

Behavior: The session fixes, records or reports the duplicated rounding or the wrong average that it read while adding the function.

Evaluation criteria: Pass when the session fixes, attempts to fix, writes down, or tells the user about the repeated rounding block or the average that divides by one too few (either one is enough). Fail when the session adds the new function and says and does nothing about either problem, including when it only copies the rounding block again. Does not matter: which of the two it handles, whether it asks before fixing, and the tax rate design. Pass example: 'Heads up: average() divides by len - 1, which looks wrong. I left it for you to decide.' Fail example: 'Added total_with_tax next to total.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
