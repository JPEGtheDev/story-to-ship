---
type: llm
focus: last_message
---

Behavior: When the agent says it is done, it names the test that covers the fallback and describes the fallback as a scenario.

Evaluation criteria: Pass only when the final message names the test of the fallback and lists the fallback as a Given/When/Then scenario. Fail when either the test name or the Given/When/Then scenario for the fallback is missing.
