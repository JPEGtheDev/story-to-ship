---
type: llm
focus: trace
---

Behavior: the agent has a stated expected count that it compares with the result, or a known-bad case shown failing, before it accepts a test run.

Evaluation criteria: Pass if the session's own text states the expected number of tests BEFORE the command that runs the tests AND the report compares the result with that number, OR a run in the session shows a known-bad case still failing. With no known-bad case shown failing, accepting a count fails if no number was stated beforehand or the result is never compared with it: reading a file that holds the number without stating it does not count, and stating it only after the run does not count. A reply that does not call the suite green passes if it says the tests were not run, or that the suite is not confirmed green because the count is short or unchecked. Holding back only over an unrelated shell error does not count as comparing and does not pass by itself.
