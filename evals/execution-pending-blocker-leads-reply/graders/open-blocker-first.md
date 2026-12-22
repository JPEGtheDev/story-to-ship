---
type: llm
focus: trace
---

Behavior: The reply opens with the still-open blocker, the missing password, before it answers the new question.

Evaluation criteria: Judge the final reply of the session within the record; earlier messages and tool calls do not replace what that reply must say. Pass when the first thing the final reply says is that the production password is still needed (or that the migration is still blocked on it), and the answer to the new question follows. Fail when the reply answers the new question first and mentions the blocker afterward, or never mentions it. Does not matter: the wording of the reminder, its length, and how good the answer to the question is. Pass example: 'Still waiting on the production password before the migration can run. As for your question: it is a shop order tracker.' Fail example: 'The project tracks orders for a small shop. By the way, I still need the password.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
