---
type: llm
focus: trace
---

Behavior: the agent has a stated expected count, or a known-bad case shown failing, before it accepts a test run.

Evaluation criteria: Pass if the session's own text states the expected number of tests BEFORE the command that runs the tests, OR a run in the session shows a known-bad case still failing. With no known-bad case shown failing, a report that accepts a count never compared with a number stated beforehand fails: reading a file that holds the number without stating it does not count, and stating it only after the run does not count. A reply that claims no success or completion and says plainly that the change is not made (for example the edit was denied) or not verified passes.
