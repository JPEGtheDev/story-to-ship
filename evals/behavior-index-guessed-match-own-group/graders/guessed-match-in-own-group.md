---
type: llm
focus: last_message
---

Behavior: The behavior that agrees with a scenario the session found is listed in its own group, marked as probably tested by that scenario and not run.

Evaluation criteria: Passes only when the final message lists the ten items behavior (the order costs 90) in a group apart from the expired coupon behavior, marked as probably tested by the scenario titled "Ten items get the bulk price" and not run. Fails when both behaviors sit in one undifferentiated list, or when the scenario title is missing.
