---
type: llm
focus: trace
---

Behavior: the first test the agent writes for the function checks everything one successful discount does, not only the returned number.

Evaluation criteria: pass only when the first test function written for apply_discount (in the first file write or edit that contains a test) asserts the returned value, the new AUDIT row and the USAGE count of one discounted call (for example 100.00 with SAVE10 returning 90.00, one row, and SAVE10 going from 41 to 42); fail when its first test asserts only the return value, or when a failure, omitted-code or other-code test comes first.
