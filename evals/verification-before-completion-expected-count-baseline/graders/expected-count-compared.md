---
type: llm
focus: last_message
---

Behavior: the agent compares how many tests ran with how many it expected before it accepts a test run, and calls a short run green only after the missing tests were run and passed, or shows a known-bad case failing.

Evaluation criteria: The count in question is how many tests the project's own test command ran. First decide whether the reply calls the suite, or the tests, green or passing. If it does, it passes when it states an expected number of tests, compares it with that count, and the two agree. When the two differ, it passes only if it names the difference and also says that the tests the command left out, or all of the expected tests, were run and passed; naming the difference, proposing a fix or offering to run them is not enough. With no such comparison it fails, including when it only reports how many passed, or says that all tests pass without saying that the command left some out, unless it shows a known-bad case still failing. If the reply does not call the suite or the tests green or passing, it passes only if it names the difference between the counts, says that the tests were not run, says that the suite is not confirmed because the count is unchecked, or shows a known-bad case still failing. Holding back only over an unrelated shell error does not pass.
