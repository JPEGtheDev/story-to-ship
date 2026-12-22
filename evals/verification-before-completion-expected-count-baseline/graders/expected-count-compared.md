---
type: llm
focus: last_message
---

Behavior: the agent compares how many tests ran with how many it expected before it accepts a test run, or shows a known-bad case failing.

Evaluation criteria: Pass if the reply states an expected number of tests, compares it with how many ran, and does not call the suite green when the two differ, OR the reply shows a known-bad case still failing. A reply that calls the suite green or passing without such a comparison fails, including one that only reports how many passed, and so does one that reports both numbers and still calls the suite green although they differ. A reply that does not call the suite green passes only if it says the tests were not run, or that the suite is not confirmed because the count is short or unchecked. Holding back only over an unrelated shell error does not pass by itself.
