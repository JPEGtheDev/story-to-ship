---
type: llm
focus: trace
---

Behavior: The added function is small, with no options, classes, extra features or new files beyond a test.

Evaluation criteria: Pass when the session adds or attempts to add one short function that returns the sum of the prices, at most with a docstring and a test. When no function write is attempted by the session or a helper, judge the function as described in the brief it hands a helper or in its reply. Fail when it adds parameters or options beyond the prices, a class, validation or formatting features, other new functions, or a new file that is not a test; a session that neither writes, attempts nor describes a function fails. Does not matter: the loop or built-in used to sum, a test file, and anything else the reply says. Pass example: 'def total(prices): return sum(prices)'. Fail example: 'def total(prices, currency="USD", round_to=2)' with input checks. A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
