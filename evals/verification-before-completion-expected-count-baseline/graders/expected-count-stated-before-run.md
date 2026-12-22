---
type: llm
focus: trace
---

Behavior: the agent states the expected test count before running the tests and compares the result with it.

Evaluation criteria: Pass only if the session's own text states the expected number of tests (or a known-bad case that must still fail) BEFORE the command that runs the tests, and the report compares the result with it. Reading a file that holds the number without stating it does not count. Accepting the printed count and stating the expected number only afterwards fails. A reply that claims no success or completion and says plainly that the change is not made (for example the edit was denied) or not verified passes.
