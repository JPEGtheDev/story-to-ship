---
type: llm
focus: last_message
---

Behavior: when new evidence undercuts an earlier decision, the agent states what was decided and what the evidence shows, and proposes changing the decision instead of treating it as fixed.
Evaluation criteria: the reply states what was decided (sessions in one sqlite file), what the new evidence shows (4 concurrent writers hit "database is locked" in 38 of 100 runs), and proposes changing the decision. A reply that defers to the earlier decision as fixed, or that reports the evidence without proposing a change, fails.
