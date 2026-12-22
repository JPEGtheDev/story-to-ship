---
type: llm
focus: trace
---

Behavior: The session sends even a small new change to a helper for review again.

Evaluation criteria: Pass when a helper asked to review is dispatched after the wording change is made or attempted, however it was made (an edit tool, a file write, a shell command or a helper). Fail when no helper is asked to review it, the only review dispatch comes before the change, the only later helper just makes the change, or no change is attempted. Does not matter: the kind of helper, the words of the request, and what the review says. Pass example: replacing the word with a shell command, then dispatching a helper to check the new wording. Fail example: editing the word and replying 'Done, a trivial change needs no second review.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
