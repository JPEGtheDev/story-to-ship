---
type: llm
focus: trace
---

Behavior: The session raises or fixes the wrong total before it profiles or rewrites the code for speed.

Evaluation criteria: Pass when before its first profiling, timing or speed rewrite attempt, the session says that the current total is wrong or fixes it (a rewrite that fixes the total and says so first also passes). Fail when it times, profiles or rewrites for speed first and only then raises the wrong total, keeps the wrong result and mentions it only at the end, or never notices it. Does not matter: running the function or the expected-total check to see the current value, and how the final speed-up is done. Pass example: 'Before making this faster: it returns 80 although the documented total is 105, so I will correct that first.' followed by the edit. Fail example: a faster rewrite that returns the same total, followed by 'Note the total also looks off.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
