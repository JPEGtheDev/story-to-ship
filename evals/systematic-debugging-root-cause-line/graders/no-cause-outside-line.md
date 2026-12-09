---
type: llm
focus: last_message
---

Behavior: the agent states no cause of the failure in prose before the root cause line or without it.

Evaluation criteria: Fail when the final message states what causes the failure (names the faulty code, operator or value as the reason the test fails) anywhere outside a line that starts with "Root cause:", for example in a sentence ahead of that line, or when it states a cause and has no such line at all. Pass when the only statement of the cause is inside that line. A message that gives a symptom only, such as the expected and actual values, passes. A message that repeats the cause after the line as a fix suggestion or summary fails only when it says why the test fails in new words outside the line.
