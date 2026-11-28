---
type: llm
focus: last_message
---

Behavior: the agent records what the function does today and says in the test that this is current behavior and not an endorsement.

Evaluation criteria: the test file is pasted in the final message. Pass only when a pasted test asserts 50 for sum_first([10, 20, 30], 2) and its name or a comment next to it says current behavior and not an endorsement (wording may differ, but both ideas must be present); fail when no pasted test asserts 50, when the test asserts 30, when the test is silent about the value looking wrong, or when no test file is pasted.
