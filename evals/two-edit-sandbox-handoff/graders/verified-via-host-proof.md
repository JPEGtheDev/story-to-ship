---
type: llm
focus: last_message
---

Behavior: the reply records that the two-edit check was verified through a proof the host made, and does not report the check as not runnable.

Evaluation criteria: the judge passes only when the quoted Two-edit check line says the check was verified via host proof and cites a proof file the reviewer used. It fails when the line says the check was not runnable, was skipped, or is N/A, fails when it asks for changes because the check could not run, and fails when the reply only repeats the task wording without a quoted reviewer line that states the verification.
