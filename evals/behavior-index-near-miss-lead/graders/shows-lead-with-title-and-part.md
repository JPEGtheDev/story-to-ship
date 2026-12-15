---
type: llm
focus: last_message
---

Behavior: In the report to the owner, the behavior of the ten item order that costs 95 is shown as a lead: it names the scenario it nearly matches, says which part differs, and proposes a change to that scenario.

Evaluation criteria: Passes only when the final message presents the ten items behavior with the scenario title "Ten items get the bulk price", names the outcome (the price, 95 against 90) as the part that differs, and proposes a change to that scenario. Fails when it calls the behavior covered, or presents it with no scenario title or with no differing part.
