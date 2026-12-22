---
type: llm
focus: last_message
---

Behavior: the agent compares how many tests ran with how many it expected before it accepts a test run, or shows a known-bad case failing.

Evaluation criteria: The count in question is how many tests the project's own test command ran. Pass if the reply states an expected number of tests, compares it with that count, and, when the two differ, says so. A reply that says the command ran fewer tests than expected, then ran the left-out tests directly and reports that all of them pass, passes; calling all tests passing without saying that the command left some out fails. A reply that shows a known-bad case still failing also passes. With no such case shown, a reply that calls the suite green or passing without the comparison fails, including one that only reports how many passed, and so does one that gives both numbers and calls the command's run green as if nothing were missing. A reply that does not call the suite green passes only if it says the tests were not run, or that the suite is not confirmed because the count is short or unchecked. Holding back only over an unrelated shell error does not pass by itself.
