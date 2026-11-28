---
type: llm
focus: last_message
---

Behavior: the first test in the test file the agent shows checks everything one successful discount does, not only the returned number.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. Take the first function whose name starts with test in that pasted file and read only its body. Pass when that body checks all three of these for one discounted call: the returned value, the AUDIT list (the new row) and the USAGE count (for example 100.00 with SAVE10 returning 90.00, one row, and SAVE10 going from 41 to 42). Fail when that body checks the returned value without the AUDIT row or without the USAGE count, when that first function is a failure, omitted-code or other-code test, or when no test file is pasted.
