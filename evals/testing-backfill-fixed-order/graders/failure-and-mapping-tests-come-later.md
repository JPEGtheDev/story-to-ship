---
type: llm
focus: last_message
---

Behavior: after the first full-output test, the agent adds tests for the failure cases and the other inputs.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. First find the first test that checks the returned value, the LEDGER row and the REDEEMED count of one discounted call; call it the full-output test. Failure-case tests are tests of an amount of 0 or less raising ValueError, of an unknown voucher, or of an amount under 25.00 (unchanged). Other-input tests are tests of a call with no voucher, or of a voucher other than the one the full-output test uses. Pass only when all of these hold: a full-output test exists, at least one failure-case test and at least one other-input test appear after it, and no failure-case or other-input test appears before it. Fail in every other case, including when no test file is pasted, when no full-output test exists, when only one of the two kinds appears after it, and when any test of either kind comes before it.
