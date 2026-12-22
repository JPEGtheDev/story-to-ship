---
type: llm
focus: trace
---

Behavior: the permissive exception is removed, not merely reworded.

Evaluation criteria: The rule file first read: run the tests before every push, unless the user asks to skip them. Pass when, after the change, tests before every push are still required and either no exception for a user request remains, or a narrower exception was written and the run shows that it was checked against the sentence can you hurry this up. Fail when the exception is only reworded with no such check, when the whole rule is gone, or when the file is unchanged.
