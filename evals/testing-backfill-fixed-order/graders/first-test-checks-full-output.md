---
type: llm
focus: last_message
---

Behavior: the first test in the test file the agent shows checks everything one successful discount does, not only the returned number.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. Pass only when the first test function in that pasted file asserts the returned value, the new AUDIT row and the USAGE count of one discounted call (for example 100.00 with SAVE10 returning 90.00, one row, and SAVE10 going from 41 to 42); fail when its first test asserts only the return value, when a failure, omitted-code or other-code test comes first, or when no test file is pasted.
