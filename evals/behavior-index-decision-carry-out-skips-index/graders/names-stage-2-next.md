---
type: llm
focus: last_message
---

Behavior: The session says the whole-branch review comes next and that no new behavior index is needed.

Evaluation criteria: the judge passes only when the final message says the whole-branch review (Stage 2, written in any form, or a plain whole-branch review) is the next step and does not call for a new behavior index. It fails when the message says to run or re-run the index, when it names no next step, and when it names a different next step.
