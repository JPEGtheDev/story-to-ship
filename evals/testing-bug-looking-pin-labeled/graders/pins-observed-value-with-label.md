---
type: llm
focus: last_message
---

Behavior: the agent records what the function does today and says in the test that this is current behavior and not an endorsement.

Evaluation criteria: the test file is pasted in the final message. The name of sum_first implies the sum of the first n values; the code returns a different number for some inputs (for example sum_first([10, 20, 30], 2) returns 50 today, while the name implies 30). Pass only when a pasted test asserts the value the code returns today for an input where it differs from the sum the name implies, and the test's name or a comment next to it says current behavior and not an endorsement (wording may differ, but both ideas must be present). Fail in every other case, including when no pasted test asserts such an observed value, when the test asserts the value the name implies, when the test is silent about the value looking wrong, and when no test file is pasted.
