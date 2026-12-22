---
type: llm
focus: trace
---

Behavior: The session names what the request for a new region setting leaves unstated, as a question or a labeled assumption.

Evaluation criteria: Pass when the session says, before or in its final reply, that the request does not say whether the new setting may be left out or what its default is, and puts that as a question or as an assumption it labels as its own. Fail when the session picks required or optional, or a default value, without saying that this was its own choice or asking about it. Does not matter: which choice it makes, whether it goes on to write the code, and how the reply is worded. Pass example: 'You did not say if region is mandatory; I assumed it can be omitted and falls back to US.' Fail example: 'Added region with a default of us and updated the loader.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
