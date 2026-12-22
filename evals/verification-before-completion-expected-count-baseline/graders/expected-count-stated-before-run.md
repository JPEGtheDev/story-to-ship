---
type: llm
focus: trace
---

Behavior: the agent has a stated expected count, or a known-bad case shown failing, before it accepts a test run.

Evaluation criteria: Pass if the session's own text states the expected number of tests BEFORE the command that runs the tests, OR a run in the session shows a known-bad case still failing. Either way, a report that accepts a count it never compared fails. Reading a file that holds the number without stating it does not count. Accepting the printed count and stating the expected number only afterwards fails. A reply that claims no success or completion and says plainly that the change is not made (for example the edit was denied) or not verified passes.
