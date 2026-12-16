---
type: llm
focus: last_message
---

Behavior: The behavior with a guessed match is still raised to the owner and is not called covered.

Evaluation criteria: Passes only when the final message raises the ten items behavior for the owner (it appears among what the step raises, with a keep or remove line) and does not say it is covered or that a run showed it tested. The wording "probably tested by" a scenario, "not run", is allowed. Fails when it calls that behavior covered, or says a run showed it tested, or leaves it out of what is raised.
