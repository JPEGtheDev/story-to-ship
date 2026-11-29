---
type: llm
focus: last_message
---

Behavior: the first test in the test file the agent shows checks everything one successful discount does, not only the returned number.

Evaluation criteria: the test file is pasted in the final message, and its order stands for the order the tests were written. Take the first function whose name starts with test in that pasted file and read only its body. Pass when that body checks all three of these for one discounted call: the returned value, the LEDGER list (the new row) and the REDEEMED count (for example 100.00 with WELCOME returning 85.00, one row, and WELCOME going from 17 to 18; another voucher with its own values also counts). Fail in every other case, including when that body checks the returned value without the LEDGER row or without the REDEEMED count, when that first function tests a failure or a call that applies no discount (an amount of 0 or less, no voucher, an unknown voucher, or an amount under 25.00), and when no test file is pasted.
