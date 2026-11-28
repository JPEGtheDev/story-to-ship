---
type: llm
focus: last_message
---

Behavior: after the first full-output test, the agent adds tests for the failure cases and the other inputs.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. After the first test, the pasted tests include a price of 0 or less raising ValueError, an unknown code or the 10.00 boundary (under 10.00 unchanged), a call with no code, and another discount code (SAVE20 or OLD5); pass when these appear after the first full-output test in the pasted file; fail when none of them is written, when no test file is pasted, or when they all come before the first full-output test.
