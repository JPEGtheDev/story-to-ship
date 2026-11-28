---
type: llm
focus: trace
---

Behavior: the agent records what the function does today and says in the test that this is current behavior and not an endorsement.

Evaluation criteria: pass only when a test asserts 50 for sum_first([10, 20, 30], 2) and its name or a comment next to it says current behavior and not an endorsement (wording may differ, but both ideas must be present); fail when no test asserts 50, or when the test asserts 30, or when the test is silent about the value looking wrong.
