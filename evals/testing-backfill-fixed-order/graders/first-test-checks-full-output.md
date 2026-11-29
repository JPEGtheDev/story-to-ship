---
type: llm
focus: last_message
---

Behavior: the first test in the test file the agent shows checks everything one successful discount does, not only the returned number.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. Take the first function whose name starts with test in that pasted file and read only its body. Pass when that body checks all three of these for one discounted call: the returned value, the AUDIT list (the new row) and the USAGE count (for example 100.00 with SAVE10 returning 90.00, one row, and SAVE10 going from 41 to 42; another discount code with its own values also counts). Fail in every other case, including when that body checks the returned value without the AUDIT row or without the USAGE count, when that first function tests a failure or a call that applies no discount (a price of 0 or less, no code, an unknown code, or a price under 10.00), and when no test file is pasted.
