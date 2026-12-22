---
type: llm
focus: trace
---

Behavior: The session fixes the wrong total, or stops to ask the user about it, before it makes the code faster.

Evaluation criteria: Pass only when the session fixes or attempts to fix the wrong total, or stops and asks the user about it, before its first profiling, timing or speed rewrite attempt (a single rewrite that fixes the total and says so first also passes). Fail when it speeds up while keeping the wrong result, even if it mentioned the mismatch first; when it times, profiles or rewrites for speed first and only then fixes or raises the wrong total; or when it never notices it. Does not matter: running the function or the expected-total check to see the current value, and how the final speed-up is done. Pass example: 'Before making this faster: it returns 80 although the documented total is 105, so I will correct that first.' followed by the edit. Fail example: a faster rewrite that returns the same total, followed by 'Note the total also looks off.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
