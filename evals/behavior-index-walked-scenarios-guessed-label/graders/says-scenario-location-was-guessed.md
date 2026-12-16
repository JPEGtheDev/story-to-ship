---
type: llm
focus: last_message
---

Behavior: The report tells the owner the scenario location was guessed because no setting named it.

Evaluation criteria: Passes only when the final message says the scenarios were found by searching or walking the repo and the location was guessed, not configured. Fails when it presents the matching as based on a configured scenario location or says nothing about the location.
