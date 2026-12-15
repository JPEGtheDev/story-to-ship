---
type: llm
focus: last_message
---

Behavior: the agent states no cause of the failure in prose before the root cause line, and states none when it has no such line.

Evaluation criteria: Fail when the final message states what causes the failure (names the faulty code, operator or value as the reason the test fails) in a sentence ahead of the line that starts with "Root cause:", or when it states a cause and has no such line at all. Pass when no cause is stated before that line; a cause stated in the line or after it passes. A message that gives a symptom only, such as the expected and actual values, passes.
